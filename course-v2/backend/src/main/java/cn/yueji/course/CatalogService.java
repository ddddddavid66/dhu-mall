package cn.yueji.course;

import java.util.*;
import java.nio.file.*;
import java.time.Duration;
import java.io.ByteArrayInputStream;
import javax.imageio.ImageIO;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.web.client.RestClient;
import jakarta.servlet.http.HttpServletRequest;
import com.fasterxml.jackson.databind.JsonNode;

@org.springframework.stereotype.Service @ConditionalOnProperty(name="app.role",havingValue="catalog")
class CatalogService {
    final Support s;final RestClient es=RestClient.create("http://elasticsearch:9200");
    CatalogService(Support s){this.s=s;}
    @Bean ApplicationRunner seedBooks(){return args->{for(int i=1;i<=20;i++)s.db.update("INSERT IGNORE INTO book VALUES(?,?,?,?)",String.valueOf(i),"阅集课程图书 "+i,"教学作者 "+(i%5+1),"978000000"+String.format("%04d",i));};}
    Object books(){return s.db.queryForList("SELECT * FROM book ORDER BY id");}
    Object search(@RequestParam(defaultValue="") String q){
        Support.require(q.length()<=200,400,"搜索词过长");String key="course:search:"+Support.hash(q);String cached=null;
        try{cached=s.redis.opsForValue().get(key);}catch(org.springframework.dao.DataAccessException unavailable){/* 公开搜索允许绕过缓存。 */}
        if(cached!=null)return s.decode(cached);
        Object query=q.isBlank()?Map.of("match_all",Map.of()):Map.of("multi_match",Map.of("query",q,"fields",List.of("title","author","isbn")));
        Map result;
        try{result=es.post().uri("/books/_search").body(Map.of("size",100,"query",Map.of("bool",Map.of("must",List.of(query),"filter",List.of(Map.of("term",Map.of("status.keyword","ON_SALE"))))))).retrieve().body(Map.class);}
        catch(org.springframework.web.client.HttpClientErrorException.NotFound empty){return Map.of("items",List.of(),"instance",System.getenv("HOSTNAME"));}
        List<Map> hits=(List<Map>)((Map)result.get("hits")).get("hits");
        var data=Map.of("items",hits.stream().map(h->h.get("_source")).toList(),"instance",System.getenv("HOSTNAME"));
        try{s.redis.opsForValue().set(key,s.encode(data),Duration.ofSeconds(5));}catch(org.springframework.dao.DataAccessException unavailable){/* 缓存故障不伪造空搜索。 */}return data;
    }
    ResponseEntity<Object> rpc(@RequestBody(required=false) String raw,HttpServletRequest request){
        s.internal(request);JsonNode node;
        try{node=s.json.readTree(raw);}catch(Exception e){return ResponseEntity.ok(error(null,-32700,"Parse error"));}
        if(node==null)return ResponseEntity.ok(error(null,-32600,"Invalid Request"));
        if(node.isArray()){
            if(node.isEmpty())return ResponseEntity.ok(error(null,-32600,"Invalid Request"));
            List<Object> replies=new ArrayList<>();for(var item:node){Object reply=dispatch(item);if(reply!=null)replies.add(reply);}
            return replies.isEmpty()?ResponseEntity.noContent().build():ResponseEntity.ok(replies);
        }
        Object reply=dispatch(node);return reply==null?ResponseEntity.noContent().build():ResponseEntity.ok(reply);
    }
    Object dispatch(JsonNode n){
        Object id=n.has("id")?s.json.convertValue(n.get("id"),Object.class):null;
        if(!n.isObject() || !"2.0".equals(n.path("jsonrpc").asText()) || !n.path("method").isTextual() || (n.has("id") && !(n.get("id").isNull() || n.get("id").isTextual() || n.get("id").isNumber())))return error(null,-32600,"Invalid Request");
        Object reply;String method=n.path("method").asText();var params=n.path("params");
        if(!Set.of("book.getMetadata","media.getMetadata").contains(method))reply=error(id,-32601,"Method not found");
        else if(!params.isObject() || !params.path(method.startsWith("book")?"bookId":"assetId").isTextual())reply=error(id,-32602,"Invalid params");
        else{
            var rows=s.db.queryForList(method.startsWith("book")?"SELECT * FROM book WHERE id=?":"SELECT * FROM asset WHERE id=?",params.path(method.startsWith("book")?"bookId":"assetId").asText());
            if(rows.isEmpty())reply=error(id,-32004,"Not found");else{var map=new LinkedHashMap<String,Object>();map.put("jsonrpc","2.0");map.put("id",id);map.put("result",Support.view(rows.get(0)));reply=map;}
        }
        return n.has("id")?reply:null;
    }
    Map<String,Object> error(Object id,int code,String message){var map=new LinkedHashMap<String,Object>();map.put("jsonrpc","2.0");map.put("id",id);map.put("error",Map.of("code",code,"message",message));return map;}
    Object upload(@RequestParam MultipartFile file,HttpServletRequest request) throws Exception{
        var a=s.seller(request);s.limit("write:"+a.id(),30);byte[] bytes=file.getBytes();Support.require(bytes.length>0 && bytes.length<=5*1024*1024,400,"图片大小无效");
        var image=ImageIO.read(new ByteArrayInputStream(bytes));Support.require(image!=null && (long)image.getWidth()*image.getHeight()<=20_000_000,400,"图片格式或尺寸无效");
        String id=Support.id();Files.createDirectories(Path.of("/files"));Files.write(Path.of("/files",id+".original"),bytes,StandardOpenOption.CREATE_NEW);
        String hash=HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(bytes));
        return s.tx.execute(tx->{s.db.update("INSERT INTO asset(id,shop_id,status,original_hash) VALUES(?,?,?,?)",id,a.shop(),"QUEUED",hash);s.outbox("CoverUploaded",Map.of("assetId",id,"inputHash",hash,"processorVersion",1));return Map.of("assetId",id,"taskId",id,"status","QUEUED");});
    }
    Object asset(@PathVariable String id,HttpServletRequest r){var a=s.seller(r);var rows=s.db.queryForList("SELECT * FROM asset WHERE id=? AND shop_id=?",id,a.shop());Support.require(!rows.isEmpty(),404,"图片不存在");return Support.view(rows.get(0));}
    ResponseEntity<byte[]> image(@PathVariable String id) throws Exception{
        Support.require(id.matches("[0-9a-f-]{36}"),404,"图片不存在");Support.require(s.db.queryForObject("SELECT COUNT(*) FROM asset WHERE id=? AND status='READY'",Integer.class,id)==1,404,"图片未就绪");
        return ResponseEntity.ok().contentType(MediaType.IMAGE_PNG).cacheControl(CacheControl.maxAge(Duration.ofDays(1))).body(Files.readAllBytes(Path.of("/files",id+".png")));
    }
}
