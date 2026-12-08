import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import Dashboard from './views/Dashboard.vue'
import Inventory from './views/Inventory.vue'
import Orders from './views/Orders.vue'
import Demand from './views/Demand.vue'
import Spending from './views/Spending.vue'
import Reports from './views/Reports.vue'
import Restocking from './views/Restocking.vue'

// Routes with meta.filters === false don't use the global filters, so App hides the FilterBar there
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: Dashboard },
    { path: '/inventory', component: Inventory },
    { path: '/orders', component: Orders },
    { path: '/demand', component: Demand },
    { path: '/restocking', component: Restocking, meta: { filters: false } },
    { path: '/spending', component: Spending },
    { path: '/reports', component: Reports, meta: { filters: false } }
  ]
})

const app = createApp(App)
app.use(router)
app.mount('#app')
