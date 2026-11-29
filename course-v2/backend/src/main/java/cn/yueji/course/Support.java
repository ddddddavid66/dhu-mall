package cn.yueji.course;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.*;
import com.nimbusds.jwt.*;
import java.util.*;
import java.time.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.springframework.stereotype.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import jakarta.servlet.http.HttpServletRequest;

@Component
class Support {
    final SqlRepository db; final StringRedisTemplate redis; final ObjectMapper json; final TransactionTemplate tx;
    Support(SqlRepository db,StringRedisTemplate redis,ObjectMapper json,TransactionTemplate tx) {
        this.db=db;this.redis=redis;this.json=json;this.tx=tx;
    }
    record Actor(String id,String role,String shop,String sid) {}
    static String id() { return UUID.randomUUID().toString(); }
    static String hash(String s) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8))); }
        catch(Exception e) { throw new IllegalStateException(e); }
    }
    String encode(Object o) { try { return json.writeValueAsString(o); } catch(Exception e){throw new IllegalStateException(e);} }
    Map<String,Object> decode(String s) { try { return json.readValue(s,Map.class); } catch(Exception e){throw new IllegalArgumentException(e);} }
    static void require(boolean ok,int status,String reason) { if(!ok) throw new ResponseStatusException(HttpStatus.valueOf(status),reason); }
    Actor actor(HttpServletRequest r) {
        try {
            String bearer=r.getHeader("Authorization");
            require(bearer!=null && bearer.startsWith("Bearer "),401,"请登录");
            var jwt=SignedJWT.parse(bearer.substring(7));
            require(JWSAlgorithm.HS256.equals(jwt.getHeader().getAlgorithm()) && jwt.verify(new MACVerifier(System.getenv("JWT_KEY"))),401,"凭据无效");
            var c=jwt.getJWTClaimsSet();
            require("yueji-course".equals(c.getIssuer()) && c.getExpirationTime().after(new Date()),401,"登录已过期");
            String sid=c.getStringClaim("sid");
            require(Boolean.TRUE.equals(redis.hasKey("course:session:"+sid)),401,"会话已失效");
            return new Actor(c.getSubject(),c.getStringClaim("role"),c.getStringClaim("shop"),sid);
        } catch(ResponseStatusException e){throw e;}
        catch(org.springframework.dao.DataAccessException e){throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"会话服务不可用");}
        catch(Exception e){throw new ResponseStatusException(HttpStatus.UNAUTHORIZED,"凭据无效");}
    }
    Actor seller(HttpServletRequest r) { var a=actor(r); require("SELLER".equals(a.role()),403,"需要卖家身份");return a; }
    void internal(HttpServletRequest r) { require(MessageDigest.isEqual(Objects.toString(r.getHeader("X-Service-Key"),"").getBytes(StandardCharsets.UTF_8),System.getenv("SERVICE_KEY").getBytes(StandardCharsets.UTF_8)),403,"内部接口"); }
    String token(Map<String,Object> account,String sid) {
        try {
            var c=new JWTClaimsSet.Builder().issuer("yueji-course").subject(account.get("id").toString()).claim("sid",sid)
                    .claim("role",account.get("role")).claim("shop",account.get("shop_id")).expirationTime(Date.from(Instant.now().plusSeconds(900))).build();
            var jwt=new SignedJWT(new JWSHeader(JWSAlgorithm.HS256),c);jwt.sign(new MACSigner(System.getenv("JWT_KEY")));return jwt.serialize();
        } catch(Exception e){throw new IllegalStateException(e);}
    }
    void outbox(String kind,Map<String,Object> payload) {
        db.update("INSERT INTO outbox(id,kind,payload) VALUES(?,?,?)",id(),kind,encode(payload));
    }
    void limit(String key,int maximum) {
        var script=new DefaultRedisScript<Long>("local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],60) end; return n",Long.class);
        Long n=redis.execute(script,List.of("course:limit:"+hash(key)));
        require(n!=null && n<=maximum,429,"请求过于频繁");
    }
    static Map<String,Object> view(Map<String,Object> row) {
        var result=new LinkedHashMap<String,Object>();
        row.forEach((key,value)->{
            var name=new StringBuilder();boolean upper=false;
            for(char c:key.toCharArray()){if(c=='_'){upper=true;continue;}name.append(upper?Character.toUpperCase(c):c);upper=false;}
            result.put(name.toString(),value instanceof java.math.BigDecimal d?d.toPlainString():value instanceof java.sql.Timestamp t?t.toInstant().toString():value);
        });return result;
    }
}
