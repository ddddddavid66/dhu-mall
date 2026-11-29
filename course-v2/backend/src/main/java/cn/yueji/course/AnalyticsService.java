package cn.yueji.course;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Service;

@Service
@ConditionalOnProperty(name="app.role",havingValue="trade")
class AnalyticsService {
    private final Support support;
    AnalyticsService(Support support) { this.support=support; }

    private static String source(Object value) {
        String source=Objects.toString(value,"");
        Support.require(Set.of("SIMULATED","LIVE_DEMO").contains(source),400,"报表来源无效");
        return source;
    }
    private static String identifier(Object value) {
        String id=Objects.toString(value,"");
        Support.require(id.matches("[A-Za-z0-9-]{1,36}"),400,"报表对象编号无效");
        return id;
    }
    private static LocalDate date(Object value) {
        try { return LocalDate.parse(Objects.toString(value,"")); }
        catch(java.time.DateTimeException invalid) { throw new IllegalArgumentException("报表日期无效",invalid); }
    }
    private static long positive(Object value) {
        try {
            long number=new BigDecimal(Objects.toString(value,"")).longValueExact();
            Support.require(number>0,400,"统计数量和金额必须为正整数");
            return number;
        } catch(ArithmeticException invalid) { throw new IllegalArgumentException("统计值溢出或不是整数",invalid); }
    }
    private record Line(LocalDate date,String shop,String book,long quantity,long cents) {}

    Object export(String day,HttpServletRequest request) {
        support.internal(request);LocalDate paidDate=date(day);
        return support.db.queryForList("SELECT id AS orderItemId,DATE(CONVERT_TZ(paid_at,'+00:00','+08:00')) AS paidDate,shop_id AS shopId,book_id AS bookId,quantity,CAST(amount*100 AS SIGNED) AS paidCents FROM sale_order WHERE paid_at IS NOT NULL AND DATE(CONVERT_TZ(paid_at,'+00:00','+08:00'))=?",paidDate);
    }
    Object reports(String day,String origin,HttpServletRequest request) {
        var actor=support.seller(request);
        return support.db.queryForList("SELECT * FROM daily_report WHERE source=? AND paid_date=? AND shop_id=? ORDER BY quantity DESC,book_id",source(origin),date(day),actor.shop()).stream().map(Support::view).toList();
    }
    Object imports(Map<String,Object> input,HttpServletRequest request) {
        support.internal(request);
        String origin=source(input.get("source"));
        String run=Objects.toString(input.get("runId"),"");
        Support.require(run.matches("[A-Za-z0-9-]{1,80}"),400,"统计批次无效");
        Support.require(input.get("dates") instanceof List<?>,400,"必须明确指定完整替换的日期分区");
        var rawDates=(List<?>)input.get("dates");
        Support.require(!rawDates.isEmpty() && rawDates.size()<=31,400,"一次导入需包含1至31个日期");
        var dates=new TreeSet<LocalDate>();rawDates.forEach(value->dates.add(date(value)));
        Support.require(dates.size()==rawDates.size(),400,"日期分区不可重复");
        Support.require(input.get("rows") instanceof List<?>,400,"统计行格式无效");
        var rawRows=(List<?>)input.get("rows");
        Support.require(rawRows.size()<=100000,400,"统计行过多");
        var lines=new ArrayList<Line>();var keys=new HashSet<String>();
        for(Object item:rawRows) {
            Support.require(item instanceof Map<?,?>,400,"统计行格式无效");
            var row=(Map<?,?>)item;
            var line=new Line(date(row.get("date")),identifier(row.get("shopId")),identifier(row.get("bookId")),positive(row.get("quantity")),positive(row.get("cents")));
            Support.require(dates.contains(line.date()),400,"统计行超出声明日期分区");
            Support.require(keys.add(line.date()+"/"+line.shop()+"/"+line.book()),400,"统计分组重复");
            lines.add(line);
        }
        // 规范顺序后计算内容摘要，重试时不依赖 JSON 字段或统计行的排列顺序。
        lines.sort(Comparator.comparing(Line::date).thenComparing(Line::shop).thenComparing(Line::book));
        String hash=Support.hash(origin+"\n"+dates+"\n"+lines);
        var result=Map.of("imported",true,"runId",run,"source",origin,"partitions",dates.size(),"rows",lines.size());
        return support.tx.execute(tx->{
            support.db.update("INSERT INTO report_run(source,run_id,content_hash) VALUES(?,?,?) ON DUPLICATE KEY UPDATE run_id=run_id",origin,run,hash);
            var stored=support.db.queryForMap("SELECT * FROM report_run WHERE source=? AND run_id=? FOR UPDATE",origin,run);
            Support.require(hash.equals(stored.get("content_hash")),409,"该统计批次已用于其他内容");
            if(Boolean.TRUE.equals(stored.get("completed")))return result;
            // 固定日期顺序加锁，整批删除和写入在同一事务中完成；空结果也能清除旧分组。
            for(LocalDate day:dates) {
                support.db.update("INSERT INTO report_partition(source,paid_date,run_id) VALUES(?,?,?) ON DUPLICATE KEY UPDATE source=source",origin,day,run);
                support.db.queryForMap("SELECT run_id FROM report_partition WHERE source=? AND paid_date=? FOR UPDATE",origin,day);
                support.db.update("DELETE FROM daily_report WHERE source=? AND paid_date=?",origin,day);
                support.db.update("UPDATE report_partition SET run_id=? WHERE source=? AND paid_date=?",run,origin,day);
            }
            for(Line line:lines)support.db.update("INSERT INTO daily_report(source,paid_date,shop_id,book_id,quantity,cents,run_id) VALUES(?,?,?,?,?,?,?)",origin,line.date(),line.shop(),line.book(),line.quantity(),line.cents(),run);
            support.db.update("UPDATE report_run SET completed=TRUE WHERE source=? AND run_id=?",origin,run);
            return result;
        });
    }
}
