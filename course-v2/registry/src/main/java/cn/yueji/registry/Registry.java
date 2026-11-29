package cn.yueji.registry;
import org.springframework.boot.*;import org.springframework.boot.autoconfigure.*;import org.springframework.cloud.netflix.eureka.server.EnableEurekaServer;
@SpringBootApplication @EnableEurekaServer public class Registry {public static void main(String[] a){SpringApplication.run(Registry.class,a);}}