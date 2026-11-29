package cn.yueji.course;

import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;
import org.springframework.web.server.ResponseStatusException;
import jakarta.servlet.http.HttpServletRequest;

@RestControllerAdvice
class ApiErrors {
    @ExceptionHandler(ResponseStatusException.class) ResponseEntity<?> business(ResponseStatusException e,HttpServletRequest r){
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("code","HTTP_"+e.getStatusCode().value(),"message",Objects.toString(e.getReason(),"操作失败"),"traceId",Support.id()));
    }
    @ExceptionHandler({IllegalArgumentException.class,org.springframework.http.converter.HttpMessageNotReadableException.class}) ResponseEntity<?> invalid(Exception e){return ResponseEntity.badRequest().body(Map.of("code","INVALID_INPUT","message","输入格式无效","traceId",Support.id()));}
}
