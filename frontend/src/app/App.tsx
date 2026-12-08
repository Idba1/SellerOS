import { useEffect } from 'react'
import { resolveRoute } from './routes'
import { AppLayout } from './AppLayout'
import { Card } from '../ui/primitives'
import { Dashboard } from '../dashboard/Dashboard'
import { ProductCreatePage, ProductDetailPage, Products } from '../products/Products'
import { Inventory, InventoryDetailPage } from '../inventory/Inventory'
import { CustomerDetailPage, Customers } from '../customers/Customers'
import { ExpenseDetailPage, Expenses } from '../expenses/Expenses'
import { Profit } from '../profit/Profit'
import { Assistant } from '../assistant/Assistant'
import { Advisor } from '../advisor/Advisor'
import { Segments } from '../segments/Segments'
import { Forecast } from '../forecast/Forecast'
import { Simulator } from '../simulator/Simulator'
import { OrderCreatePage, OrderDetailPage, OrderInvoicePage, Orders } from '../orders/Orders'
import { Analytics } from '../analytics/Analytics'
import { Notifications } from '../notifications/Notifications'
import { AuthenticationPage, PasswordRecoveryPage, PasswordResetPage } from '../auth/AuthPage'
import { StoreProfilePage, StoreSetupPage } from '../stores/StorePages'

export function App() {
  const productDetailMatch = window.location.pathname.match(/^\/products\/([0-9a-f-]{20,})\/?$/i)
  const productCreateMatch = window.location.pathname.match(/^\/products\/new\/?$/i)
  const orderDetailMatch = window.location.pathname.match(/^\/orders\/([0-9a-f-]{20,})\/?$/i)
  const orderCreateMatch = window.location.pathname.match(/^\/orders\/new\/?$/i)
  const orderInvoiceMatch = window.location.pathname.match(/^\/orders\/([0-9a-f-]{20,})\/invoice\/?$/i)
  const customerDetailMatch = window.location.pathname.match(/^\/customers\/([0-9a-f-]{20,})\/?$/i)
  const inventoryDetailMatch = window.location.pathname.match(/^\/inventory\/([0-9a-f-]{20,})\/?$/i)
  const expenseDetailMatch = window.location.pathname.match(/^\/expenses\/([0-9a-f-]{20,})\/?$/i)
  const route = resolveRoute(window.location.pathname)
  const title = productCreateMatch ? 'Add product' : productDetailMatch ? 'Product details' : orderCreateMatch ? 'Create order' : orderInvoiceMatch ? 'Invoice' : orderDetailMatch ? 'Order details' : customerDetailMatch ? 'Customer details' : inventoryDetailMatch ? 'Inventory details' : expenseDetailMatch ? 'Expense details' : route?.title ?? 'Page not found'
  useEffect(() => { document.title = `${title} | SellerOS` }, [title])
  if (route?.path === '/login') return <AuthenticationPage />
  if (route?.path === '/forgot-password') return <PasswordRecoveryPage />
  if (route?.path === '/reset-password') return <PasswordResetPage />
  if (route?.path === '/store/setup') return <StoreSetupPage />
  if (route?.path === '/') return <AppLayout title={title} path={route.path}><Dashboard /></AppLayout>
  if (route?.path === '/analytics') return <AppLayout title={title} path={route.path}><Analytics /></AppLayout>
  if (route?.path === '/notifications') return <AppLayout title={title} path={route.path}><Notifications /></AppLayout>
  if (route?.path === '/orders') return <AppLayout title={title} path={route.path}><Orders /></AppLayout>
  if (orderCreateMatch) return <AppLayout title={title} path="/orders"><OrderCreatePage /></AppLayout>
  if (orderInvoiceMatch) return <AppLayout title={title} path="/orders"><OrderInvoicePage orderId={orderInvoiceMatch[1]} /></AppLayout>
  if (orderDetailMatch) return <AppLayout title={title} path="/orders"><OrderDetailPage orderId={orderDetailMatch[1]} /></AppLayout>
  if (route?.path === '/products') return <AppLayout title={title} path={route.path}><Products /></AppLayout>
  if (productCreateMatch) return <AppLayout title={title} path="/products"><ProductCreatePage /></AppLayout>
  if (productDetailMatch) return <AppLayout title={title} path="/products"><ProductDetailPage productId={productDetailMatch[1]} /></AppLayout>
  if (route?.path === '/inventory') return <AppLayout title={title} path={route.path}><Inventory /></AppLayout>
  if (inventoryDetailMatch) return <AppLayout title={title} path="/inventory"><InventoryDetailPage stockUnitId={inventoryDetailMatch[1]} /></AppLayout>
  if (route?.path === '/customers') return <AppLayout title={title} path={route.path}><Customers /></AppLayout>
  if (customerDetailMatch) return <AppLayout title={title} path="/customers"><CustomerDetailPage customerId={customerDetailMatch[1]} /></AppLayout>
  if (route?.path === '/expenses') return <AppLayout title={title} path={route.path}><Expenses /></AppLayout>
  if (expenseDetailMatch) return <AppLayout title={title} path="/expenses"><ExpenseDetailPage expenseId={expenseDetailMatch[1]} /></AppLayout>
  if (route?.path === '/profit') return <AppLayout title={title} path={route.path}><Profit /></AppLayout>
  if (route?.path === '/assistant') return <AppLayout title={title} path={route.path}><Assistant /></AppLayout>
  if (route?.path === '/advisor') return <AppLayout title={title} path={route.path}><Advisor /></AppLayout>
  if (route?.path === '/segments') return <AppLayout title={title} path={route.path}><Segments /></AppLayout>
  if (route?.path === '/forecast') return <AppLayout title={title} path={route.path}><Forecast /></AppLayout>
  if (route?.path === '/simulator') return <AppLayout title={title} path={route.path}><Simulator /></AppLayout>
  if (route?.path === '/settings') return <AppLayout title={title} path={route.path}><StoreProfilePage /></AppLayout>
  return <AppLayout title="Page not found" path={undefined}><Card className="feature-placeholder"><h1>Page not found</h1><p>Use the navigation to choose a workspace, or return to the dashboard.</p><a className="button" href="/">Return to dashboard</a></Card></AppLayout>
}
