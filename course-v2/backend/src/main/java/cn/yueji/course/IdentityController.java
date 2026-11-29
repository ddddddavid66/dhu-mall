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


@RestController @ConditionalOnProperty(name="app.role",havingValue="identity")
class IdentityController {
 final IdentityService service;
 IdentityController(IdentityService service){this.service=service;}
@PostMapping("/api/v1/auth/login") Map<String,Object> login(@RequestBody Map<String,String> input,HttpServletRequest r,HttpServletResponse response) { return service.login(input,r,response); }
@PostMapping("/api/v1/auth/refresh") Map<String,Object> refresh(HttpServletRequest r,HttpServletResponse response) { return service.refresh(r,response); }
@PostMapping("/api/v1/auth/logout") Map<String,Object> logout(HttpServletRequest r,HttpServletResponse response) { return service.logout(r,response); }
@GetMapping("/api/v1/me") Object me(HttpServletRequest r) { return service.me(r); }
}