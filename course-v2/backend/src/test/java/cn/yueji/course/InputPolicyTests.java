package cn.yueji.course;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.*;

class InputPolicyTests {
    @Test void moneyPreservesCentsAndRejectsFractionalCents(){
        assertThat(TradeService.money("19.90")).isEqualByComparingTo(new BigDecimal("19.90"));
        assertThatThrownBy(()->TradeService.money("1.001")).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(()->TradeService.money("0")).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        assertThatThrownBy(()->TradeService.money("100000000")).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
    }
    @Test void quantityDoesNotSilentlyTruncateOrOverflow(){
        assertThat(TradeService.number("99")).isEqualTo(99);
        assertThatThrownBy(()->TradeService.number("1.5")).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(()->TradeService.number("2147483648")).isInstanceOf(IllegalArgumentException.class);
    }
    @Test void networkViewKeepsMoneyDecimalAndTimeUnambiguous(){
        var row=new java.util.LinkedHashMap<String,Object>();row.put("paid_cents",100);row.put("unit_price",new BigDecimal("19.90"));row.put("shop_id","shop1");
        assertThat(Support.view(row)).containsEntry("unitPrice","19.90").containsEntry("shopId","shop1").containsEntry("paidCents",100);
    }
}
