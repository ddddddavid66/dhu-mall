package cn.yueji.course;

import org.springframework.context.annotation.*;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.web.client.RestClient;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.amqp.core.*;

@Configuration
class Infrastructure {
    @Bean SecurityFilterChain security(HttpSecurity http) throws Exception {
        return http.csrf(c->c.disable()).authorizeHttpRequests(a->a.anyRequest().permitAll()).build();
    }
    @Bean BCryptPasswordEncoder passwords() { return new BCryptPasswordEncoder(); }
    @Bean @LoadBalanced RestClient.Builder services() { return RestClient.builder(); }
    @Bean Declarables messaging() {
        var exchange=new DirectExchange("course.events",true,false);
        var offers=new Queue("course.offers",true);
        var covers=new Queue("course.covers",true);
        var dead=new Queue("course.dead",true);
        var retryOffers=QueueBuilder.durable("course.retry.offers").ttl(10000).deadLetterExchange("course.events").deadLetterRoutingKey("OfferChanged").build();
        var retryCovers=QueueBuilder.durable("course.retry.covers").ttl(10000).deadLetterExchange("course.events").deadLetterRoutingKey("CoverUploaded").build();
        return new Declarables(exchange,offers,covers,dead,retryOffers,retryCovers,
                BindingBuilder.bind(retryOffers).to(exchange).with("retry.offers"),
                BindingBuilder.bind(retryCovers).to(exchange).with("retry.covers"),
                BindingBuilder.bind(offers).to(exchange).with("OfferChanged"),
                BindingBuilder.bind(covers).to(exchange).with("CoverUploaded"),
                BindingBuilder.bind(dead).to(exchange).with("dead"));
    }
}
