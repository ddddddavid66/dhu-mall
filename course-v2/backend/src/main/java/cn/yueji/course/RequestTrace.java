package cn.yueji.course;

import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.IOException;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
class RequestTrace extends OncePerRequestFilter {
    protected void doFilterInternal(HttpServletRequest request,HttpServletResponse response,FilterChain chain) throws ServletException,IOException {
        String trace=request.getHeader("X-Request-Id");
        if(trace==null || !trace.matches("[A-Za-z0-9_-]{8,80}"))trace=Support.id();
        response.setHeader("X-Request-Id",trace);
        response.setHeader("X-Service-Instance",System.getenv("HOSTNAME"));
        org.slf4j.MDC.put("traceId",trace);
        try{chain.doFilter(request,response);}finally{org.slf4j.MDC.remove("traceId");}
    }
}
