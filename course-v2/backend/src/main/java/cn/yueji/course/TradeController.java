package cn.yueji.course;
import java.util.*;
import java.math.BigDecimal;
import org.springframework.web.bind.annotation.*;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.web.client.RestClient;
import org.springframework.scheduling.annotation.Scheduled;
import jakarta.servlet.http.HttpServletRequest;


@RestController @ConditionalOnProperty(name="app.role",havingValue="trade")
class TradeController {
 final TradeService service;
 final AnalyticsService analytics;
 TradeController(TradeService service,AnalyticsService analytics){this.service=service;this.analytics=analytics;}
@GetMapping("/internal/readiness") Object readiness(HttpServletRequest request) { service.s.internal(request);service.rpc("book.getMetadata",Map.of("bookId","1"));return Map.of("status","UP"); }
@GetMapping("/api/v1/offers/{id}") Object detail(@PathVariable String id) { return service.detail(id); }
@GetMapping("/api/v1/seller/offers") Object offers(HttpServletRequest r) { return service.offers(r); }
@PostMapping("/api/v1/seller/offers") @ResponseStatus(org.springframework.http.HttpStatus.CREATED)
    Object createOffer(@RequestBody Map<String,Object> input,HttpServletRequest r) { return service.createOffer(input,r); }
@PatchMapping("/api/v1/seller/offers/{id}") Object edit(@PathVariable String id,@RequestBody Map<String,Object> input,HttpServletRequest r) { return service.edit(id,input,r); }
@PostMapping("/api/v1/seller/offers/{id}/stock-adjustments") Object stock(@PathVariable String id,@RequestBody Map<String,Object> input,HttpServletRequest r) { return service.stock(id,input,r); }
@PostMapping("/api/v1/orders") @ResponseStatus(org.springframework.http.HttpStatus.CREATED)
    Object buy(@RequestBody Map<String,Object> input,@RequestHeader("Idempotency-Key") String key,HttpServletRequest r) { return service.buy(input,key,r); }
@GetMapping("/api/v1/orders") Object myOrders(HttpServletRequest r) { return service.myOrders(r); }
@GetMapping("/api/v1/seller/orders") Object sellerOrders(HttpServletRequest r) { return service.sellerOrders(r); }
@GetMapping("/api/v1/orders/{id}") Object getOrder(@PathVariable String id,HttpServletRequest r) { return service.getOrder(id,r); }
@PostMapping("/api/v1/orders/{id}/{action}") Object action(@PathVariable String id,@PathVariable String action,HttpServletRequest r) { return service.action(id,action,r); }
@PostMapping("/api/v1/seller/orders/{id}/shipment") Object ship(@PathVariable String id,@RequestBody Map<String,String> input,HttpServletRequest r) { return service.ship(id,input,r); }
@GetMapping("/internal/analytics/order-lines") Object export(@RequestParam String date,HttpServletRequest r) { return analytics.export(date,r); }
@PostMapping("/internal/analytics/results") Object imports(@RequestBody Map<String,Object> input,HttpServletRequest r) { return analytics.imports(input,r); }
@GetMapping("/api/v1/seller/reports/daily") Object reports(@RequestParam String date,@RequestParam(defaultValue="LIVE_DEMO") String source,HttpServletRequest r) { return analytics.reports(date,source,r); }
}
