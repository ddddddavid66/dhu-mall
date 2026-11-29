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


@RestController @ConditionalOnProperty(name="app.role",havingValue="catalog")
class CatalogController {
 final CatalogService service;
 CatalogController(CatalogService service){this.service=service;}
@GetMapping("/api/v1/books") Object books() { return service.books(); }
@GetMapping("/api/v1/search") Object search(@RequestParam(defaultValue="") String q) { return service.search(q); }
@PostMapping("/rpc") ResponseEntity<Object> rpc(@RequestBody(required=false) String raw,HttpServletRequest request) { return service.rpc(raw,request); }
@PostMapping("/api/v1/media/covers") @ResponseStatus(HttpStatus.ACCEPTED)
    Object upload(@RequestParam MultipartFile file,HttpServletRequest request) throws Exception { return service.upload(file,request); }
@GetMapping("/api/v1/media/covers/{id}") Object asset(@PathVariable String id,HttpServletRequest r) { return service.asset(id,r); }
@GetMapping("/api/v1/media/files/{id}") ResponseEntity<byte[]> image(@PathVariable String id) throws Exception { return service.image(id); }
}