package cn.yueji.course;

import java.util.*;
import org.springframework.stereotype.Repository;
import org.springframework.jdbc.core.JdbcTemplate;

/** 统一持久化入口；不调用HTTP、消息或支付适配器。 */
@Repository
class SqlRepository {
    private final JdbcTemplate jdbc;
    SqlRepository(JdbcTemplate jdbc){this.jdbc=jdbc;}
    List<Map<String,Object>> queryForList(String sql,Object... args){return jdbc.queryForList(sql,args);}
    Map<String,Object> queryForMap(String sql,Object... args){return jdbc.queryForMap(sql,args);}
    <T> T queryForObject(String sql,Class<T> type,Object... args){return jdbc.queryForObject(sql,type,args);}
    int update(String sql,Object... args){return jdbc.update(sql,args);}
}
