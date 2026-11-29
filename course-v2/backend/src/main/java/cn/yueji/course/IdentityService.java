package cn.yueji.course;

import java.util.*;
import java.time.Duration;
import org.springframework.web.bind.annotation.*;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import jakarta.servlet.http.*;
import org.springframework.http.ResponseCookie;

@org.springframework.stereotype.Service @ConditionalOnProperty(name="app.role",havingValue="identity")
class IdentityService {
    final Support s; final BCryptPasswordEncoder passwords;
    IdentityService(Support s,BCryptPasswordEncoder passwords){this.s=s;this.passwords=passwords;}
    @Bean ApplicationRunner seedAccounts(){return args->{
        if(s.db.queryForObject("SELECT COUNT(*) FROM account",Integer.class)>0)return;
        s.db.update("INSERT INTO account VALUES(?,?,?,?,?)","buyer","reader_a",passwords.encode(System.getenv("BUYER_PASSWORD")),"BUYER",null);
        for(int i=1;i<=3;i++)s.db.update("INSERT INTO account VALUES(?,?,?,?,?)","seller"+i,"merchant_"+(char)('a'+i-1),passwords.encode(System.getenv("SELLER_PASSWORD")),"SELLER","shop"+i);
    };}
    Map<String,Object> login(@RequestBody Map<String,String> input,HttpServletRequest r,HttpServletResponse response){
        s.limit("login:"+r.getRemoteAddr(),10);
        var rows=s.db.queryForList("SELECT * FROM account WHERE username=?",input.get("username"));
        Support.require(rows.size()==1 && passwords.matches(input.getOrDefault("password",""),rows.get(0).get("password_hash").toString()),401,"用户名或密码错误");
        return issue(rows.get(0),Support.id(),Support.id(),604800,response);
    }
    Map<String,Object> issue(Map<String,Object> account,String sid,String family,long ttl,HttpServletResponse response){
        String refresh=Support.id()+Support.id(),csrf=Support.id();
        s.redis.opsForValue().set("course:session:"+sid,account.get("id").toString(),Duration.ofSeconds(ttl));
        s.redis.opsForValue().set("course:family:"+family,sid,Duration.ofSeconds(ttl));
        s.redis.opsForValue().set("course:refresh:"+Support.hash(refresh),s.encode(Map.of("user",account.get("id"),"sid",sid,"csrf",csrf,"family",family)),Duration.ofSeconds(ttl));
        response.addHeader("Set-Cookie",ResponseCookie.from("course_refresh",refresh).httpOnly(true).sameSite("Strict").path("/api/v1/auth").maxAge(Duration.ofSeconds(ttl)).build().toString());
        return Map.of("accessToken",s.token(account,sid),"csrfToken",csrf,"username",account.get("username"),"role",account.get("role"),"shopId",Objects.toString(account.get("shop_id"),""));
    }
    Map<String,Object> take(HttpServletRequest r){
        Support.require(System.getenv("ALLOWED_ORIGIN").equals(r.getHeader("Origin")),403,"来源无效");
        String token=Arrays.stream(Optional.ofNullable(r.getCookies()).orElse(new Cookie[0])).filter(c->c.getName().equals("course_refresh")).map(Cookie::getValue).findFirst().orElse("");
        String key="course:refresh:"+Support.hash(token);
        // Lua原子验证并消耗刷新令牌，避免并发刷新重复使用。
        var script=new org.springframework.data.redis.core.script.DefaultRedisScript<String>("local v=redis.call('GET',KEYS[1]); if not v then return nil end; if cjson.decode(v).csrf~=ARGV[1] then return nil end; local ttl=redis.call('TTL',KEYS[1]); if ttl<1 then return nil end; redis.call('SETEX',KEYS[2],ttl,v); redis.call('DEL',KEYS[1]); return v",String.class);
        String retired="course:retired:"+Support.hash(token);
        String raw=s.redis.execute(script,List.of(key,retired),Objects.toString(r.getHeader("X-CSRF-Token"),""));
        if(raw==null){
            String replay=s.redis.opsForValue().get(retired);
            if(replay!=null){var old=s.decode(replay);if(Objects.equals(old.get("csrf"),r.getHeader("X-CSRF-Token"))){
                String sid=s.redis.opsForValue().get("course:family:"+old.get("family"));if(sid!=null)s.redis.delete("course:session:"+sid);
                s.redis.delete("course:family:"+old.get("family"));
            }}
        }
        Support.require(raw!=null,401,"刷新凭据无效");return s.decode(raw);
    }
    Map<String,Object> refresh(HttpServletRequest r,HttpServletResponse response){
        var old=take(r);Long ttl=s.redis.getExpire("course:session:"+old.get("sid"),java.util.concurrent.TimeUnit.SECONDS);Support.require(ttl!=null && ttl>0,401,"会话失效");
        s.redis.delete("course:session:"+old.get("sid"));
        return issue(s.db.queryForMap("SELECT * FROM account WHERE id=?",old.get("user")),Support.id(),old.get("family").toString(),ttl,response);
    }
    Map<String,Object> logout(HttpServletRequest r,HttpServletResponse response){
        var old=take(r);s.redis.delete("course:session:"+old.get("sid"));s.redis.delete("course:family:"+old.get("family"));
        response.addHeader("Set-Cookie",ResponseCookie.from("course_refresh","").path("/api/v1/auth").httpOnly(true).sameSite("Strict").maxAge(0).build().toString());return Map.of("loggedOut",true);
    }
    Object me(HttpServletRequest r){return s.actor(r);}
}
