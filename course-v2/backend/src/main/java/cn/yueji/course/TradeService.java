package cn.yueji.course;

import java.util.*;
import java.math.BigDecimal;
import org.springframework.web.bind.annotation.*;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.web.client.RestClient;
import org.springframework.scheduling.annotation.Scheduled;
import jakarta.servlet.http.HttpServletRequest;

@org.springframework.stereotype.Service @ConditionalOnProperty(name="app.role",havingValue="trade")
class TradeService {
    final Support s; final RestClient catalog;
    TradeService(Support s,RestClient.Builder services){this.s=s;catalog=services.baseUrl("http://catalog").defaultHeader("X-Service-Key",System.getenv("SERVICE_KEY")).build();}
    Map<String,Object> rpc(String method,Object params){
        Map<String,Object> result;
        try { result=catalog.post().uri("/rpc").body(Map.of("jsonrpc","2.0","id",Support.id(),"method",method,"params",params)).retrieve().body(Map.class); }
        catch(org.springframework.web.client.RestClientException | IllegalArgumentException | IllegalStateException unavailable) {
            throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE,"书目服务尚未就绪",unavailable);
        }
        Support.require(result!=null && !result.containsKey("error"),409,"书目或资产不可用");return (Map<String,Object>)result.get("result");
    }
    Map<String,Object> offer(String id,boolean locked){var rows=s.db.queryForList("SELECT * FROM offer WHERE id=?"+(locked?" FOR UPDATE":""),id);Support.require(!rows.isEmpty(),404,"商品不存在");return rows.get(0);}
    Map<String,Object> order(String id,boolean locked){var rows=s.db.queryForList("SELECT * FROM sale_order WHERE id=?"+(locked?" FOR UPDATE":""),id);Support.require(!rows.isEmpty(),404,"订单不存在");return rows.get(0);}
    void owner(Map<String,Object> row,Support.Actor a){Support.require(a.shop()!=null && a.shop().equals(row.get("shop_id")),404,"资源不存在");}
    void publish(Map<String,Object> row){s.outbox("OfferChanged",Support.view(row));}
    Object detail(@PathVariable String id){return Support.view(offer(id,false));}
    Object offers(HttpServletRequest r){var a=s.seller(r);return s.db.queryForList("SELECT * FROM offer WHERE shop_id=? ORDER BY id",a.shop()).stream().map(Support::view).toList();}
    Object createOffer(@RequestBody Map<String,Object> input,HttpServletRequest r){
        var a=s.seller(r);s.limit("write:"+a.id(),30);
        String bookId=Objects.toString(input.get("bookId"),"");
        var book=rpc("book.getMetadata",Map.of("bookId",bookId));
        BigDecimal price=money(input.get("price"));int stock=number(input.get("stock"));Support.require(stock>=0,400,"库存不可为负");
        String id=Support.id();return s.tx.execute(tx->{
            s.db.update("INSERT INTO offer(id,shop_id,book_id,title,author,isbn,price,stock,status) VALUES(?,?,?,?,?,?,?,?,?)",id,a.shop(),bookId,book.get("title"),book.get("author"),book.get("isbn"),price,stock,"ON_SALE");
            var row=offer(id,false);publish(row);return Support.view(row);
        });
    }
    static int number(Object value){try{return new BigDecimal(value.toString()).intValueExact();}catch(Exception e){throw new IllegalArgumentException("integer required");}}
    static BigDecimal money(Object value){try{var p=new BigDecimal(value.toString()).setScale(2,java.math.RoundingMode.UNNECESSARY);Support.require(p.signum()>0 && p.compareTo(new BigDecimal("99999999.99"))<=0,400,"价格无效");return p;}catch(ArithmeticException e){throw new IllegalArgumentException(e);}}
    Object edit(@PathVariable String id,@RequestBody Map<String,Object> input,HttpServletRequest r){
        var a=s.seller(r);s.limit("write:"+a.id(),30);
        String cover=Objects.toString(input.get("coverAssetId"),"");
        if(!cover.isBlank()){var asset=rpc("media.getMetadata",Map.of("assetId",cover));Support.require(a.shop().equals(asset.get("shopId")) && "READY".equals(asset.get("status")),409,"封面未就绪或不属于当前店铺");}
        return s.tx.execute(tx->{var row=offer(id,true);owner(row,a);
            Support.require(((Number)row.get("version")).longValue()==Long.parseLong(input.get("version").toString()),409,"商品已变更，请刷新");
            String status=Objects.toString(input.getOrDefault("status",row.get("status")));Support.require(Set.of("ON_SALE","OFF_SHELF").contains(status),400,"状态无效");
            var price=money(input.getOrDefault("price",row.get("price")));
            s.db.update("UPDATE offer SET price=?,status=?,version=version+1,cover_asset_id=? WHERE id=?",price,status,cover.isBlank()?row.get("cover_asset_id"):cover,id);
            row=offer(id,false);publish(row);return Support.view(row);
        });
    }
    Object stock(@PathVariable String id,@RequestBody Map<String,Object> input,HttpServletRequest r){
        var a=s.seller(r);s.limit("write:"+a.id(),30);int delta=number(input.get("delta"));
        Support.require(!Objects.toString(input.get("reason"),"").isBlank(),400,"请填写调整原因");
        return s.tx.execute(tx->{var row=offer(id,true);owner(row,a);Support.require(((Number)row.get("version")).longValue()==Long.parseLong(input.get("version").toString()),409,"版本冲突");
            Support.require(s.db.update("UPDATE offer SET stock=stock+?,version=version+1 WHERE id=? AND stock+?>=reserved",delta,id,delta)==1,409,"库存不足以调整");
            row=offer(id,false);publish(row);return Support.view(row);
        });
    }
    Object buy(@RequestBody Map<String,Object> input,@RequestHeader("Idempotency-Key") String key,HttpServletRequest r){
        var a=s.actor(r);Support.require("BUYER".equals(a.role()),403,"需要买家身份");Support.require(key.length()<=100 && !key.isBlank(),400,"幂等键无效");s.limit("write:"+a.id(),30);
        int quantity=number(input.get("quantity"));Support.require(quantity>=1 && quantity<=99,400,"数量应为1至99");
        String hash=Support.hash(s.encode(input));
        return s.tx.execute(tx->{
            s.db.update("INSERT INTO idempotency(user_id,idem_key,request_hash) VALUES(?,?,?) ON DUPLICATE KEY UPDATE idem_key=idem_key",a.id(),key,hash);
            var idem=s.db.queryForMap("SELECT * FROM idempotency WHERE user_id=? AND idem_key=? FOR UPDATE",a.id(),key);
            Support.require(hash.equals(idem.get("request_hash")),409,"幂等键已用于其他请求");if(idem.get("response")!=null)return s.decode(idem.get("response").toString());
            var row=offer(input.get("offerId").toString(),true);Support.require("ON_SALE".equals(row.get("status")),409,"商品已下架");
            var price=money(row.get("price"));Support.require(price.compareTo(money(input.get("expectedPrice")))==0,409,"价格已变化，请重新确认");
            Support.require(s.db.update("UPDATE offer SET reserved=reserved+?,version=version+1 WHERE id=? AND stock-reserved>=?",quantity,row.get("id"),quantity)==1,409,"库存不足");
            String id=Support.id();s.db.update("INSERT INTO sale_order(id,buyer_id,shop_id,offer_id,book_id,title,quantity,amount,status) VALUES(?,?,?,?,?,?,?,?,?)",id,a.id(),row.get("shop_id"),row.get("id"),row.get("book_id"),row.get("title"),quantity,price.multiply(BigDecimal.valueOf(quantity)),"PENDING_PAYMENT");
            var result=Support.view(order(id,false));s.db.update("UPDATE idempotency SET response=? WHERE user_id=? AND idem_key=?",s.encode(result),a.id(),key);publish(offer(row.get("id").toString(),false));return result;
        });
    }
    Object myOrders(HttpServletRequest r){var a=s.actor(r);return s.db.queryForList("SELECT * FROM sale_order WHERE buyer_id=? ORDER BY created_at DESC",a.id()).stream().map(Support::view).toList();}
    Object sellerOrders(HttpServletRequest r){var a=s.seller(r);return s.db.queryForList("SELECT * FROM sale_order WHERE shop_id=? ORDER BY created_at DESC",a.shop()).stream().map(Support::view).toList();}
    Object getOrder(@PathVariable String id,HttpServletRequest r){var a=s.actor(r);var row=order(id,false);Support.require(a.id().equals(row.get("buyer_id")) || Objects.equals(a.shop(),row.get("shop_id")),404,"订单不存在");return Support.view(row);}
    Object action(@PathVariable String id,@PathVariable String action,HttpServletRequest r){
        Support.require(Set.of("mock-payment","cancel","receipt").contains(action),404,"操作不存在");var a=s.actor(r);s.limit("write:"+a.id(),30);
        return s.tx.execute(tx->{var row=order(id,true);Support.require(a.id().equals(row.get("buyer_id")),404,"订单不存在");String status=row.get("status").toString();int q=((Number)row.get("quantity")).intValue();
            if(action.equals("mock-payment")){
                if(Set.of("PAID","SHIPPED","COMPLETED").contains(status))return Support.view(row);
                Support.require(status.equals("PENDING_PAYMENT"),409,"当前订单不可支付");
                s.db.update("UPDATE offer SET stock=stock-?,reserved=reserved-?,version=version+1 WHERE id=?",q,q,row.get("offer_id"));s.db.update("UPDATE sale_order SET status='PAID',paid_at=UTC_TIMESTAMP(3) WHERE id=?",id);
            }else if(action.equals("cancel")){
                if(status.equals("CANCELLED"))return Support.view(row);Support.require(status.equals("PENDING_PAYMENT"),409,"当前订单不可取消");
                s.db.update("UPDATE offer SET reserved=reserved-?,version=version+1 WHERE id=?",q,row.get("offer_id"));s.db.update("UPDATE sale_order SET status='CANCELLED' WHERE id=?",id);
            }else{
                if(status.equals("COMPLETED"))return Support.view(row);Support.require(status.equals("SHIPPED"),409,"当前订单不可收货");s.db.update("UPDATE sale_order SET status='COMPLETED' WHERE id=?",id);
            }
            publish(offer(row.get("offer_id").toString(),false));return Support.view(order(id,false));
        });
    }
    Object ship(@PathVariable String id,@RequestBody Map<String,String> input,HttpServletRequest r){
        var a=s.seller(r);Support.require(!input.getOrDefault("carrier","").isBlank() && !input.getOrDefault("trackingNo","").isBlank(),400,"请填写物流信息");
        return s.tx.execute(tx->{var row=order(id,true);owner(row,a);if(row.get("status").equals("SHIPPED"))return Support.view(row);Support.require(row.get("status").equals("PAID"),409,"当前订单不可发货");s.db.update("UPDATE sale_order SET status='SHIPPED',carrier=?,tracking_no=? WHERE id=?",input.get("carrier"),input.get("trackingNo"),id);return Support.view(order(id,false));});
    }
    @Scheduled(fixedDelay=60000) void expire(){
        for(var row:s.db.queryForList("SELECT id FROM sale_order WHERE status='PENDING_PAYMENT' AND created_at<DATE_SUB(UTC_TIMESTAMP(3),INTERVAL 30 MINUTE) LIMIT 100"))s.tx.execute(tx->{var o=order(row.get("id").toString(),true);if(!o.get("status").equals("PENDING_PAYMENT"))return null;
            s.db.update("UPDATE offer SET reserved=reserved-?,version=version+1 WHERE id=?",o.get("quantity"),o.get("offer_id"));s.db.update("UPDATE sale_order SET status='CANCELLED' WHERE id=?",o.get("id"));publish(offer(o.get("offer_id").toString(),false));return null;});
    }
}
