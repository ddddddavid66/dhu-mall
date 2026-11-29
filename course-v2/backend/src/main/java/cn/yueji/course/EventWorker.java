package cn.yueji.course;

import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnExpression;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.core.*;
import org.springframework.web.client.RestClient;
import org.springframework.http.MediaType;
import io.micrometer.core.instrument.MeterRegistry;

@Component @ConditionalOnExpression("'${app.role}' != 'identity'")
class EventWorker {
    final Support s;final RabbitTemplate rabbit;final MeterRegistry metrics;final String role;
    final RestClient es=RestClient.create("http://elasticsearch:9200");
    final RestClient fn=RestClient.builder().requestFactory(new org.springframework.http.client.SimpleClientHttpRequestFactory(){{setConnectTimeout(2000);setReadTimeout(40000);}}).baseUrl("http://fnserver:8080").build();
    EventWorker(Support s,RabbitTemplate rabbit,MeterRegistry metrics,@Value("${app.role}") String role){this.s=s;this.rabbit=rabbit;this.metrics=metrics;this.role=role;rabbit.setMandatory(true);}
    void send(String route,String id,String payload) throws Exception{
        send(route,id,payload,0);
    }
    void send(String route,String id,String payload,int attempt) throws Exception{
        var props=new MessageProperties();props.setContentType("application/json");props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);props.setMessageId(id);
        props.setHeader("course-attempt",attempt);
        var correlation=new CorrelationData(Support.id());rabbit.send("course.events",route,new Message(payload.getBytes(StandardCharsets.UTF_8),props),correlation);
        if(!correlation.getFuture().get(5,TimeUnit.SECONDS).isAck() || correlation.getReturned()!=null)throw new IllegalStateException("Message not confirmed");
    }
    @Scheduled(fixedDelay=1000,initialDelay=10000) void tick(){
        for(var event:s.db.queryForList("SELECT * FROM outbox WHERE published=FALSE AND next_attempt<=UTC_TIMESTAMP(3) ORDER BY id LIMIT 10")){
            try{send(event.get("kind").toString(),event.get("id").toString(),event.get("payload").toString());s.db.update("UPDATE outbox SET published=TRUE WHERE id=?",event.get("id"));metrics.counter("course.outbox", "result","published").increment();}
            catch(Exception e){s.db.update("UPDATE outbox SET attempts=attempts+1,next_attempt=DATE_ADD(UTC_TIMESTAMP(3),INTERVAL 10 SECOND) WHERE id=?",event.get("id"));break;}
        }
        if(!role.equals("catalog"))return;
        // 发布确认与消费提交之间崩溃时，恢复已过期的资产任务；重复事件仍由回执去重。
        s.db.update("UPDATE outbox o JOIN asset a ON a.id=JSON_UNQUOTE(JSON_EXTRACT(o.payload,'$.assetId')) SET o.published=FALSE,o.next_attempt=DATE_ADD(UTC_TIMESTAMP(3),INTERVAL 10 SECOND) WHERE o.kind='CoverUploaded' AND o.published=TRUE AND ((a.status='RUNNING' AND a.lease_until<UTC_TIMESTAMP(3)) OR (a.status='QUEUED' AND a.next_attempt<DATE_SUB(UTC_TIMESTAMP(3),INTERVAL 60 SECOND)))");
        for(String kind:List.of("offers","covers")){
            try{rabbit.execute(channel->{var delivery=channel.basicGet("course."+kind,false);if(delivery==null)return null;long tag=delivery.getEnvelope().getDeliveryTag();
                String event=delivery.getProps().getMessageId();
                try{
                    if(s.db.queryForObject("SELECT COUNT(*) FROM event_receipt WHERE event_id=?",Integer.class,event)>0){channel.basicAck(tag,false);return null;}
                    var payload=s.decode(new String(delivery.getBody(),StandardCharsets.UTF_8));if(kind.equals("offers"))project(payload);else thumbnail(payload);
                    s.db.update("INSERT IGNORE INTO event_receipt(event_id,kind) VALUES(?,?)",event,kind);channel.basicAck(tag,false);
                }
                catch(Exception failure){
                    var headers=delivery.getProps().getHeaders();int attempt=headers!=null && headers.get("course-attempt") instanceof Number n?n.intValue():0;
                    try{send(attempt>=3?"dead":"retry."+kind,event,new String(delivery.getBody(),StandardCharsets.UTF_8),attempt+1);channel.basicAck(tag,false);}
                    catch(Exception unknown){channel.basicNack(tag,false,true);}
                    metrics.counter("course.event.failures","queue",kind).increment();
                }
                return null;});}catch(Exception ignored){metrics.counter("course.broker.unavailable").increment();}
        }
    }
    void project(Map<String,Object> payload){
        String id=payload.get("id").toString();long version=((Number)payload.get("version")).longValue();
        var rows=s.db.queryForList("SELECT version FROM projection WHERE offer_id=?",id);
        if(!rows.isEmpty() && ((Number)rows.get(0).get("version")).longValue()>=version)return;
        try{es.put().uri("/books/_doc/"+id+"?version="+version+"&version_type=external_gte").body(payload).retrieve().toBodilessEntity();}
        catch(org.springframework.web.client.HttpClientErrorException.Conflict old){return;}
        s.db.update("INSERT INTO projection VALUES(?,?,?) ON DUPLICATE KEY UPDATE payload=IF(version<VALUES(version),VALUES(payload),payload),version=GREATEST(version,VALUES(version))",id,version,s.encode(payload));
    }
    void thumbnail(Map<String,Object> payload) throws Exception{
        String id=payload.get("assetId").toString();var row=s.db.queryForMap("SELECT * FROM asset WHERE id=?",id);
        if(row.get("status").equals("READY") || row.get("status").equals("FAILED"))return;
        // 网络调用前仅短暂领取租约；不在函数处理期间占用数据库事务。
        int claimed=s.db.update("UPDATE asset SET status='RUNNING',lease_until=DATE_ADD(UTC_TIMESTAMP(3),INTERVAL 60 SECOND) WHERE id=? AND next_attempt<=UTC_TIMESTAMP(3) AND (status='QUEUED' OR (status='RUNNING' AND lease_until<UTC_TIMESTAMP(3)))",id);
        if(claimed==0)throw new IllegalStateException("Asset lease or backoff active");
        try{
            byte[] input=Files.readAllBytes(Path.of("/files",id+".original"));
            String function=System.getenv("FN_FUNCTION_ID");if(function==null || function.isBlank())throw new IllegalStateException("Function not configured");
            byte[] output=fn.post().uri("/invoke/"+function).contentType(MediaType.IMAGE_PNG).body(input).retrieve().body(byte[].class);
            var image=javax.imageio.ImageIO.read(new java.io.ByteArrayInputStream(output));Support.require(image!=null && Math.max(image.getWidth(),image.getHeight())<=320,502,"函数结果无效");
            Path pending=Path.of("/files",id+".tmp");Files.write(pending,output);Files.move(pending,Path.of("/files",id+".png"),StandardCopyOption.REPLACE_EXISTING,StandardCopyOption.ATOMIC_MOVE);s.db.update("UPDATE asset SET status='READY',error_code=NULL,lease_until=NULL WHERE id=?",id);metrics.counter("course.fn.calls","result","success").increment();
        }catch(Exception failure){
            int attempts=((Number)row.get("attempts")).intValue()+1;
            s.tx.execute(tx->{
                s.db.update("UPDATE asset SET attempts=?,status=?,error_code=?,lease_until=NULL,next_attempt=DATE_ADD(UTC_TIMESTAMP(3),INTERVAL 10 SECOND) WHERE id=?",attempts,attempts>=3?"FAILED":"QUEUED",failure.getClass().getSimpleName(),id);
                // 终态和死信写入同一事务，避免消息服务故障导致失败任务丢失。
                if(attempts>=3)s.outbox("dead",payload);
                return null;
            });
            if(attempts>=3)return;throw failure;
        }
    }
}
