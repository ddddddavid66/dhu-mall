<script setup>
import { ref, onMounted } from 'vue'
import { session, api, login, logout, restore } from './session'
const tab = ref('books'), error = ref(''), notice = ref(''), busy = ref(false)
const username = ref(''), password = ref(''), query = ref(''), items = ref([]), orders = ref([]), books = ref([]), reports = ref([])
const draft = ref({ bookId: '1', price: '29.90', stock: 10 })
const selected = ref(null), quantity = ref(1), reportDate = ref(new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Shanghai' })), source = ref('LIVE_DEMO')
const labels = { PENDING_PAYMENT: '待付款', PAID: '待发货', SHIPPED: '待收货', COMPLETED: '已完成', CANCELLED: '已取消' }
async function action(fn) { if (busy.value) return; busy.value = true; error.value = ''; try { await fn() } catch (e) { error.value = e.message } finally { busy.value = false } }
async function load() {
  if (tab.value === 'books') items.value = (await api(`/search?q=${encodeURIComponent(query.value)}`)).items
  if (tab.value === 'orders') orders.value = await api('/orders')
  if (tab.value === 'seller') { items.value = await api('/seller/offers'); books.value = await api('/books') }
  if (tab.value === 'shipping') orders.value = await api('/seller/orders')
  if (tab.value === 'reports') reports.value = await api(`/seller/reports/daily?date=${reportDate.value}&source=${source.value}`)
}
function go(value) { tab.value = value; selected.value = null; return action(load) }
async function signIn() { await login(username.value, password.value); password.value = ''; tab.value = session.user.role === 'SELLER' ? 'seller' : 'books'; await load() }
async function buy() {
  const result = await api('/orders', { method: 'POST', headers: { 'Idempotency-Key': crypto.randomUUID() }, body: { offerId: selected.value.id, quantity: quantity.value, expectedPrice: selected.value.price } })
  notice.value = `订单已创建：${result.id}`; selected.value = null; tab.value = 'orders'; await load()
}
async function orderAction(order, name) { await api(`/orders/${order.id}/${name}`, { method: 'POST' }); await load() }
async function publish() { await api('/seller/offers', { method: 'POST', body: draft.value }); notice.value = '图书已上架，搜索结果稍后更新。'; await load() }
async function change(item) { await api(`/seller/offers/${item.id}`, { method: 'PATCH', body: { version: item.version, price: item.price, status: item.status === 'ON_SALE' ? 'OFF_SHELF' : 'ON_SALE' } }); await load() }
async function upload(item, event) {
  const file = event.target.files?.[0]; if (!file) return
  const body = new FormData(); body.append('file', file)
  const asset = await api('/media/covers', { method: 'POST', body }); notice.value = '封面正在处理，请稍候。'
  for (let i = 0; i < 60; i++) {
    await new Promise(resolve => setTimeout(resolve, 1000))
    const task = await api(`/media/covers/${asset.assetId}`)
    if (task.status === 'FAILED') throw new Error('封面处理失败，请稍后重新上传。')
    if (task.status === 'READY') {
      await api(`/seller/offers/${item.id}`, { method: 'PATCH', body: { version: item.version, coverAssetId: asset.assetId } })
      notice.value = '封面已处理并保存。'; await load(); return
    }
  }
  throw new Error('封面仍在处理中，请稍后查询。')
}
async function ship(order, form) { await api(`/seller/orders/${order.id}/shipment`, { method: 'POST', body: { carrier: form.carrier.value, trackingNo: form.tracking.value } }); await load() }
onMounted(() => action(async () => { await restore(); await load() }))
</script>
<template>
  <header><a class="brand" href="#" @click.prevent="go('books')">阅集<span>图书商城</span></a><nav aria-label="主导航"><button @click="go('books')">找书</button><template v-if="session.user"><button v-if="session.user.role==='BUYER'" @click="go('orders')">我的订单</button><template v-else><button @click="go('seller')">我的商品</button><button @click="go('shipping')">订单发货</button><button @click="go('reports')">销量报表</button></template><span>{{ session.user.username }}</span><button @click="action(async()=>{await logout();tab='books';await load()})">退出</button></template><button v-else @click="tab='login'">登录</button></nav></header>
  <main aria-busy="busy"><p v-if="error" role="alert" class="error">{{ error }}</p><p v-if="notice" role="status" class="notice">{{ notice }}</p>
    <section v-if="tab==='login'" class="login"><h1>登录阅集</h1><p>买一本好书，也为好书找到读者。</p><form @submit.prevent="action(signIn)"><label>用户名<input v-model="username" autocomplete="username" required></label><label>密码<input v-model="password" type="password" autocomplete="current-password" required></label><button class="primary" :disabled="busy">{{ busy?'正在登录…':'登录' }}</button></form></section>
    <section v-if="tab==='books'"><h1>找到下一本想读的书</h1><form class="search" @submit.prevent="action(load)"><label class="grow">书名、作者或 ISBN<input v-model="query" type="search" placeholder="输入书名、作者或 ISBN"></label><button class="primary" :disabled="busy">搜索</button></form><p v-if="!busy&&!items.length" class="empty">暂时没有找到图书。可尝试其他关键词，或稍后查看新上架商品。</p><div class="book-list"><article v-for="item in items" :key="item.id"><img v-if="item.coverAssetId" :src="`/api/v1/media/files/${item.coverAssetId}`" :alt="`${item.title}封面`"><div v-else class="placeholder">阅集<br>{{ item.title }}</div><div class="book-copy"><h2>{{ item.title }}</h2><p>{{ item.author }} · ISBN {{ item.isbn }}</p><p>店铺 {{ item.shopId }} · 可售 {{ item.stock-item.reserved }} 本</p></div><div class="purchase"><strong>¥{{ item.price }}</strong><button class="primary" :disabled="busy||item.stock-item.reserved<1" @click="action(async()=>{if(!session.user){tab='login';return}selected=await api('/offers/'+item.id);quantity=1})">购买</button></div></article></div></section>
    <section v-if="selected" class="checkout"><h2>确认购买 {{ selected.title }}</h2><p>单价 ¥{{ selected.price }}，付款使用本地模拟。</p><form @submit.prevent="action(buy)"><label>数量<input v-model.number="quantity" type="number" min="1" max="99" required></label><button class="primary" :disabled="busy">确认下单</button><button type="button" @click="selected=null">返回选书</button></form></section>
    <section v-if="tab==='orders'||tab==='shipping'"><h1>{{ tab==='orders'?'我的订单':'店铺订单' }}</h1><button :disabled="busy" @click="action(load)">刷新订单</button><p v-if="!orders.length" class="empty">暂无订单。</p><article v-for="order in orders" :key="order.id" class="order"><div><h2>{{ order.title }} × {{ order.quantity }}</h2><small>订单 {{ order.id }}</small><p><strong>{{ labels[order.status] }}</strong> · ¥{{ order.amount }}<span v-if="order.paidAt"> · 已付款</span></p><p v-if="order.trackingNo">{{ order.carrier }} · {{ order.trackingNo }}</p></div><div v-if="tab==='orders'" class="order-actions"><template v-if="order.status==='PENDING_PAYMENT'"><button class="primary" :disabled="busy" @click="action(()=>orderAction(order,'mock-payment'))">模拟付款</button><button :disabled="busy" @click="action(()=>orderAction(order,'cancel'))">取消订单</button></template><button v-if="order.status==='SHIPPED'" class="primary" :disabled="busy" @click="action(()=>orderAction(order,'receipt'))">确认收货</button></div><form v-if="tab==='shipping'&&order.status==='PAID'" class="shipping" @submit.prevent="action(()=>ship(order,$event.target))"><label>承运方<input name="carrier" maxlength="60" required></label><label>物流单号<input name="tracking" maxlength="80" required></label><button class="primary" :disabled="busy">发货</button></form></article></section>
    <section v-if="tab==='seller'"><h1>我的商品</h1><form class="publish" @submit.prevent="action(publish)"><label>选择图书<select v-model="draft.bookId"><option v-for="book in books" :key="book.id" :value="book.id">{{ book.title }}</option></select></label><label>售价<input v-model="draft.price" type="number" min="0.01" step="0.01" required></label><label>初始库存<input v-model.number="draft.stock" type="number" min="0" required></label><button class="primary" :disabled="busy">上架图书</button></form><p v-if="!items.length" class="empty">从预置书目选择图书，开始卖书。</p><article v-for="item in items" :key="item.id" class="order"><div><h2>{{ item.title }}</h2><p>¥{{ item.price }} · 库存 {{ item.stock }}，预占 {{ item.reserved }} · {{ item.status==='ON_SALE'?'在售':'已下架' }}</p><img v-if="item.coverAssetId" class="cover-preview" :src="`/api/v1/media/files/${item.coverAssetId}`" alt="商品封面"></div><div><button :disabled="busy" @click="action(()=>change(item))">{{ item.status==='ON_SALE'?'下架':'重新上架' }}</button><label>上传商品封面<input type="file" accept="image/png,image/jpeg" :disabled="busy" @change="event=>action(()=>upload(item,event))"></label></div></article></section>
    <section v-if="tab==='reports'"><h1>每日销量</h1><form class="publish" @submit.prevent="action(load)"><label>统计日期<input v-model="reportDate" type="date" required></label><label>数据来源<select v-model="source"><option value="LIVE_DEMO">本地模拟交易</option><option value="SIMULATED">批量演示数据</option></select></label><button class="primary" :disabled="busy">查询报表</button></form><p>仅展示当前店铺；报表完成批处理后更新。</p><p v-if="!reports.length" class="empty">该日期尚无已生成的报表。</p><div class="table-wrap" v-else><table><thead><tr><th>图书</th><th>售出数量</th><th>销售额</th><th>统计批次</th></tr></thead><tbody><tr v-for="row in reports" :key="row.bookId"><td>{{ row.bookId }}</td><td>{{ row.quantity }}</td><td>¥{{ (row.cents/100).toFixed(2) }}</td><td>{{ row.runId }}</td></tr></tbody></table></div></section>
  </main><footer>阅集 · 让好书找到读者<span>课程演示环境 · 本地模拟付款</span></footer>
</template>
