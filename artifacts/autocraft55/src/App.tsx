import { useEffect, useMemo, useState, type ReactNode, type FormEvent, type ChangeEvent, type CSSProperties } from 'react';
import { QueryClient, QueryClientProvider, useQueryClient } from '@tanstack/react-query';
import { ErrorBoundary } from '@/components/error-boundary';
import { Toaster } from '@/components/ui/toaster';
import { TooltipProvider } from '@/components/ui/tooltip';
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from '@/components/ui/form';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import VehicleDamageMap, { type VehicleDamageMark } from '@/components/vehicle-damage-map';
import {
  useApproveAutoCraftExtraWork, useCreateAutoCraftAppointment, useCreateAutoCraftBay, useCreateAutoCraftClient,
  useCreateAutoCraftEmployee, useCreateAutoCraftService, useCreateAutoCraftTrackingLink, useCreateAutoCraftWorkOrder,
  useGetAutoCraftAppointments, useGetAutoCraftBays, useGetAutoCraftChecklist, useGetAutoCraftClient,
  useGetAutoCraftClients, useGetAutoCraftDashboard, useGetAutoCraftDemoInfo, useGetAutoCraftHealth,
  useGetAutoCraftIntakePdf, useGetAutoCraftPhoto, useGetAutoCraftPublicLanding, useGetAutoCraftPublicTrackedPhoto,
  useGetAutoCraftPublicTracking, useGetAutoCraftReminders, useGetAutoCraftRepairOrderPdf,
  useGetAutoCraftServices, useGetAutoCraftSession, useGetAutoCraftTeam,
  useGetAutoCraftWorkOrder, useGetAutoCraftWorkOrders, useLoginAutoCraftDemo, useLogoutAutoCraft,
  useSaveAutoCraftEstimate, useSaveAutoCraftInspection, useUpdateAutoCraftAppointment, useUpdateAutoCraftBay,
  useUpdateAutoCraftChecklistItem, useUpdateAutoCraftEmployee, useUpdateAutoCraftService,
  useUpdateAutoCraftWorkOrder, useUploadAutoCraftPhoto,
  getGetAutoCraftSessionQueryKey, getGetAutoCraftDashboardQueryKey, getGetAutoCraftWorkOrdersQueryKey,
  getGetAutoCraftAppointmentsQueryKey, getGetAutoCraftClientsQueryKey, getGetAutoCraftServicesQueryKey,
  getGetAutoCraftBaysQueryKey, getGetAutoCraftTeamQueryKey,
  getGetAutoCraftWorkOrderQueryKey, getGetAutoCraftClientQueryKey, getGetAutoCraftChecklistQueryKey, getGetAutoCraftPublicTrackingQueryKey,
  getGetAutoCraftPublicTrackedPhotoQueryKey, getGetAutoCraftPhotoQueryKey, getGetAutoCraftIntakePdfQueryKey,
  getGetAutoCraftRepairOrderPdfQueryKey,
} from '@workspace/api-client-react';
import type {
  AutoCraftRole, AutoCraftSessionUser, AutoCraftVehicleClass, AutoCraftWorkOrderStatus, AutoCraftServiceCategory,
  AutoCraftEstimateLineInput,
} from '@workspace/api-client-react';
import { Link, Route, Switch, Router as WouterRouter, useLocation, useParams } from 'wouter';
import {
  Activity, ArrowLeft, ArrowRight, CalendarDays, Camera, CarFront, Check, CheckCircle2,
  CircleHelp, ClipboardCheck, ClipboardList, Clock3, Copy, Download, Gauge,
  HardHat, LayoutDashboard, LogOut, Menu, MessageCircle, Plus, QrCode, Search, Settings2, ShieldCheck,
  Sparkles, Users, Wrench, X, MapPin, Phone, ExternalLink, CircleAlert,
} from 'lucide-react';
import NotFound from '@/pages/not-found';

const queryClient = new QueryClient();
const roleName: Record<AutoCraftRole, string> = { admin: 'Администратор', advisor: 'Сервис-консультант', detailer: 'Детейлер' };
const statusNames: Record<AutoCraftWorkOrderStatus, string> = {
  scheduled: 'Запланирован', intake: 'Приёмка', in_progress: 'В работе', quality_control: 'Контроль качества', ready: 'Готов', completed: 'Выдан',
};
const classNames: Record<AutoCraftVehicleClass, string> = { compact: 'Компакт', sedan: 'Седан', crossover: 'Кроссовер', suv: 'Внедорожник', premium: 'Премиум' };
const categoryNames: Record<AutoCraftServiceCategory, string> = { detailing: 'Детейлинг', protection: 'Защита', maintenance: 'Обслуживание', repair: 'Ремонт', materials: 'Материалы' };
const orderStatuses: AutoCraftWorkOrderStatus[] = ['scheduled', 'intake', 'in_progress', 'quality_control', 'ready', 'completed'];
const vehicleClasses: AutoCraftVehicleClass[] = ['compact', 'sedan', 'crossover', 'suv', 'premium'];
const DEMO_TRACKER_TOKEN = 'autocraft55-public-demo-tracker-token-2026';
const quickLoginNames: Record<AutoCraftRole, string> = {
  admin: 'Владелец студии',
  advisor: 'Мастер-приёмщик',
  detailer: 'Мастер-детейлер',
};
const rub = (value?: number | null) => `${new Intl.NumberFormat('ru-RU').format(value ?? 0)} ₽`;
const dateText = (value?: string | null) => value ? new Date(value).toLocaleString('ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—';
const shortDate = (value?: string | null) => value ? new Date(value).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' }) : '—';
const appAsset = (path: string) => `${import.meta.env.BASE_URL}${path.replace(/^\/+/, '').replace(/\.jpg$/i, '.webp')}`;

function PageTitle({ kicker, title, detail, action }: { kicker?: string; title: string; detail?: string; action?: ReactNode }) {
  return <header className="mb-7 flex flex-wrap items-end justify-between gap-4 fade-up"><div><div className="eyebrow mb-2">{kicker}</div><h1 className="display text-[30px] font-semibold tracking-[-.04em] md:text-[36px]">{title}</h1>{detail && <p className="mt-1 text-sm text-muted-foreground">{detail}</p>}</div>{action}</header>;
}
function Panel({ children, className = '', style }: { children: ReactNode; className?: string; style?: CSSProperties }) { return <section className={`panel ${className}`} style={style}>{children}</section>; }
function ErrorState({ retry }: { retry: () => void }) { return <div className="panel flex flex-col items-center gap-3 px-5 py-12 text-center"><CircleAlert className="text-destructive" /><b>Не удалось загрузить данные</b><p className="text-sm text-muted-foreground">Проверьте соединение и попробуйте ещё раз.</p><button className="btn btn-quiet" onClick={retry} data-testid="button-retry">Повторить</button></div>; }
function LoadingRows() { return <div className="space-y-3 p-5" aria-label="Загрузка"><div className="skeleton h-6 w-1/3" /><div className="skeleton h-12 w-full" /><div className="skeleton h-12 w-full" /><div className="skeleton h-12 w-4/5" /></div>; }
function EmptyState({ title, text, action }: { title: string; text: string; action?: ReactNode }) { return <div className="px-5 py-12 text-center"><div className="mx-auto mb-3 grid h-12 w-12 place-items-center rounded-2xl bg-accent text-primary"><Sparkles size={20} /></div><h3 className="font-semibold">{title}</h3><p className="mx-auto mt-1 max-w-sm text-sm text-muted-foreground">{text}</p>{action && <div className="mt-5">{action}</div>}</div>; }
function Status({ children, warm = false }: { children: ReactNode; warm?: boolean }) { return <span className={`status-pill ${warm ? 'bg-accent text-accent-foreground' : ''}`}><i className="status-dot" />{children}</span>; }

const navMain = [
  { path: '/dashboard', text: 'Обзор', icon: LayoutDashboard },
  { path: '/orders', text: 'Заказы', icon: ClipboardList },
  { path: '/appointments', text: 'Записи', icon: CalendarDays },
  { path: '/clients', text: 'Клиенты', icon: Users },
];
const navManage = [
  { path: '/reminders', text: 'Напоминания', icon: MessageCircle },
  { path: '/services', text: 'Прайс-лист', icon: Wrench },
  { path: '/team', text: 'Команда', icon: HardHat },
  { path: '/bays', text: 'Посты', icon: Settings2 },
];
function Shell({ children, user, logout }: { children: ReactNode; user: AutoCraftSessionUser; logout: () => void }) {
  const [mobile, setMobile] = useState(false);
  const [pathname] = useLocation();
  const primaryItems = user.role === 'detailer' ? navMain.slice(0, 2) : navMain;
  const manageItems = user.role === 'admin' ? navManage : user.role === 'advisor' ? [navManage[0]] : [];
  return <div className="shell">
    <div className="topline" />
    <aside className="sidebar fixed inset-y-0 left-0 z-30 hidden w-[244px] flex-col border-r border-sidebar-border px-4 pb-4 pt-5 md:flex">
      <Link href="/dashboard" className="mb-8 flex items-center gap-3 px-2" data-testid="link-brand"><div className="grid h-10 w-10 place-items-center rounded-xl bg-primary text-primary-foreground"><Wrench size={19} /></div><div><div className="display text-[17px] font-bold tracking-tight text-white">AutoCraft <span className="text-[#d09b75]">55</span></div><div className="text-[10px] tracking-[.16em] text-white/45">ОМСК · DETAILING</div></div></Link>
      <div className="eyebrow mb-2 px-3 text-white/40">Рабочее место</div>
      <nav className="space-y-1">{primaryItems.map(item => <Link href={item.path} key={item.path} className={`navlink ${pathname === item.path ? 'active' : ''}`} data-testid={`nav-${item.path.replace('/', 'home')}`}><item.icon size={17} /><span>{item.text}</span></Link>)}</nav>
      {manageItems.length > 0 && <><div className="eyebrow mb-2 mt-8 px-3 text-white/40">Управление</div><nav className="space-y-1">{manageItems.map(item => <Link href={item.path} key={item.path} className={`navlink ${pathname === item.path ? 'active' : ''}`} data-testid={`nav-${item.path.slice(1)}`}><item.icon size={17} /><span>{item.text}</span></Link>)}</nav></>}
      <div className="mt-auto rounded-xl border border-white/10 bg-white/[.04] p-3"><div className="eyebrow text-white/40">Шоурум</div><div className="mt-2 flex items-center gap-2 text-xs text-white/80"><MapPin size={13} className="text-[#d09b75]" /> Омск · адрес уточняется</div><Link href="/public" className="mt-3 inline-flex items-center gap-2 text-xs text-[#d09b75]" data-testid="link-public-site">Клиентский сайт <ArrowRight size={13} /></Link></div>
      <div className="mt-4 flex items-center gap-3 border-t border-white/10 px-2 pt-4"><div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-[#875d43] text-xs font-bold text-white">{user?.name?.split(' ').map(n => n[0]).join('').slice(0, 2)}</div><div className="min-w-0 flex-1"><div className="truncate text-sm font-semibold text-white">{user?.name}</div><div className="text-xs text-white/45">{user ? roleName[user.role] : ''}</div></div><button aria-label="Выйти" onClick={logout} className="rounded-lg p-2 text-white/55 hover:bg-white/10 hover:text-white" data-testid="button-logout"><LogOut size={16} /></button></div>
    </aside>
    <div className="md:pl-[244px]"><header className="sticky top-0 z-20 flex h-[68px] items-center justify-between border-b border-border bg-background/90 px-4 backdrop-blur-md md:px-8"><button className="btn btn-quiet !px-2 md:hidden" onClick={() => setMobile(!mobile)} aria-label="Открыть навигацию" data-testid="button-mobile-menu"><Menu size={19} /></button><div className="hidden items-center gap-2 text-xs text-muted-foreground md:flex"><span>Рабочая смена</span><span className="h-1 w-1 rounded-full bg-primary" /><span>Омск · центр ухода за автомобилем</span></div><div className="flex items-center gap-3"><Link href="/public" className="btn btn-quiet !min-h-9 !px-3 text-xs" data-testid="button-open-public"><ExternalLink size={14} /> Клиентский вид</Link><div className="hidden text-right sm:block"><div className="text-xs font-semibold">{user.name}</div><div className="text-[10px] text-muted-foreground">{roleName[user.role]}</div></div></div></header>
      {mobile && <nav className="absolute left-0 right-0 z-40 grid grid-cols-2 gap-1 border-b bg-card p-3 shadow-lg md:hidden">{[...primaryItems, ...manageItems].map(item => <Link key={item.path} href={item.path} className="navlink !text-foreground hover:!bg-accent" onClick={() => setMobile(false)}><item.icon size={16} />{item.text}</Link>)}</nav>}
      <main className="main-content mx-auto max-w-[1500px] px-5 py-8 md:px-8">{children}</main>
    </div>
    <nav className="mobile-nav fixed inset-x-0 bottom-0 z-20 hidden justify-around border-t border-border bg-card/95 px-2 py-2 backdrop-blur-md">{primaryItems.slice(0, 4).map(item => <Link href={item.path} key={item.path} aria-label={item.text} className={`flex flex-col items-center gap-1 px-3 py-1 text-[10px] ${location.pathname === item.path ? 'text-primary' : 'text-muted-foreground'}`}><item.icon size={19} />{item.text}</Link>)}</nav>
  </div>;
}

function Login() {
  const qc = useQueryClient();
  const [, setLocation] = useLocation();
  const info = useGetAutoCraftDemoInfo();
  const session = useGetAutoCraftSession();
  const login = useLoginAutoCraftDemo();
  const demoPassword = info.data?.demoPassword;
  const form = useForm<{ role: AutoCraftRole; password: string }>({ resolver: zodResolver(z.object({ role: z.enum(['admin', 'advisor', 'detailer']), password: z.string().min(1, 'Введите пароль') })), defaultValues: { role: 'advisor', password: '' } });
  const finishLogin = () => {
    qc.invalidateQueries({ queryKey: getGetAutoCraftSessionQueryKey() });
    setLocation('/dashboard');
  };
  const quickLogin = (role: AutoCraftRole) => {
    if (!demoPassword) return;
    login.mutate({ data: { role, password: demoPassword } }, { onSuccess: finishLogin });
  };
  useEffect(()=>{if(session.data?.authenticated)setLocation('/dashboard');},[session.data?.authenticated,setLocation]);
  if (session.data?.authenticated) return null;
  return <div className="min-h-[100dvh] bg-[#252827] text-[#f3efe8]">
    <div className="grid min-h-[100dvh] lg:grid-cols-[1.05fr_.95fr]">
      <div className="relative hidden overflow-hidden lg:block"><img src={appAsset('images/autocraft-hero.jpg')} alt="Чёрный автомобиль в студии детейлинга" className="absolute inset-0 h-full w-full object-cover opacity-65" /><div className="absolute inset-0 bg-gradient-to-t from-[#202322] via-[#202322]/25 to-[#202322]/20" /><div className="relative flex h-full flex-col justify-between p-12"><Link href="/public" className="display text-xl font-bold">AutoCraft <span className="text-[#d09b75]">55</span></Link><div><div className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/20 px-3 py-1.5 text-xs text-white/80"><span className="h-1.5 w-1.5 rounded-full bg-[#cc966c]" /> Центр ухода за автомобилем · Омск</div><h1 className="display max-w-xl text-5xl font-semibold leading-[1.05]">Точность в деталях.<br /><span className="text-[#d09b75]">Уверенность в работе.</span></h1><p className="mt-5 max-w-md text-sm leading-6 text-white/65">Заказы, клиенты и рабочие посты — в одном спокойном ритме.</p></div><div className="text-xs text-white/40">© AutoCraft 55 · Внутренняя система</div></div></div>
      <div className="flex items-center justify-center px-5 py-12"><div className="w-full max-w-[420px]"><Link href="/public" className="mb-10 inline-flex items-center gap-2 text-sm text-white/60 lg:hidden"><Wrench size={18} className="text-[#d09b75]" /> AutoCraft 55</Link><div className="eyebrow text-[#d09b75]">Внутреннее пространство</div><h2 className="display mt-3 text-3xl font-semibold">Войти в систему</h2><p className="mt-2 text-sm text-white/55">Выберите роль и войдите с демо-доступом.</p>
        {info.isLoading ? <div className="mt-8 space-y-3"><div className="skeleton h-12" /><div className="skeleton h-12" /></div> : info.isError ? <div className="mt-8 rounded-xl border border-white/15 p-4 text-sm text-white/70">Сведения о демо-доступе временно недоступны. Обновите страницу.</div> : info.data?.enabled ? <Form {...form}><form onSubmit={form.handleSubmit(values => login.mutate({ data: values }, { onSuccess: finishLogin }))} className="mt-8 space-y-5">
          <FormField control={form.control} name="role" render={({ field }) => <FormItem><FormLabel className="text-white/70">Рабочая роль</FormLabel><FormControl><select className="field !border-white/15 !bg-[#303331] !text-white" {...field} data-testid="select-login-role">{info.data.roles.map(role => <option key={role.role} value={role.role}>{role.name}</option>)}</select></FormControl><FormMessage /></FormItem>} />
          <FormField control={form.control} name="password" render={({ field }) => <FormItem><FormLabel className="text-white/70">Демо-пароль</FormLabel><FormControl><Input type="password" autoComplete="current-password" className="field !border-white/15 !bg-[#303331] !text-white" placeholder="Пароль из API" {...field} data-testid="input-login-password" /></FormControl><FormMessage /></FormItem>} />
          <div className="rounded-lg border border-white/10 bg-white/[.04] px-4 py-3 text-xs text-white/55">Демо-пароль предоставляется сервером: <strong className="font-semibold text-white/80">{info.data.demoPassword ?? 'не настроен'}</strong></div>
          {login.isError && <p role="alert" className="text-sm text-[#f2a399]">Не удалось войти. Проверьте пароль и повторите попытку.</p>}
          <Button type="submit" disabled={login.isPending} className="btn btn-primary w-full" data-testid="button-login">{login.isPending ? 'Входим…' : 'Войти'} <ArrowRight size={16} /></Button>
        </form></Form> : <div className="mt-7 rounded-xl border border-white/10 p-4 text-sm text-white/65">Демо-вход сейчас отключён. Попробуйте позже.</div>}
        {info.data?.enabled && demoPassword && <section className="mt-6" aria-label="Мгновенный демонстрационный вход">
          <div className="mb-2 text-xs font-semibold text-white/55">Мгновенный вход без ввода пароля</div>
          <div className="grid gap-2">
            {info.data.roles.map(({ role }) => <button
              key={role}
              type="button"
              onClick={() => quickLogin(role)}
              disabled={login.isPending}
              className="flex min-h-11 items-center justify-between rounded-lg border border-white/10 bg-white/[.04] px-4 text-left text-sm font-medium text-white transition hover:border-[#d09b75]/50 hover:bg-white/[.08] disabled:cursor-wait disabled:opacity-60"
              aria-label={`Войти как ${quickLoginNames[role]}`}
              data-testid={`button-quick-login-${role}`}
            >
              {quickLoginNames[role]}
              <span className="text-[#d09b75]">{login.isPending ? 'Входим…' : 'Войти'} <ArrowRight size={14} className="ml-1 inline" /></span>
            </button>)}
          </div>
          {login.isError && <p role="alert" className="mt-2 text-sm text-[#f2a399]">Не удалось выполнить вход. Попробуйте ещё раз.</p>}
        </section>}
        <div className="mt-8 border-t border-white/10 pt-5 text-xs text-white/40">Для клиентов доступна <Link href="/public" className="text-[#d09b75] underline underline-offset-2">открытая страница сервиса</Link>.</div></div></div>
    </div>
  </div>;
}

function Dashboard({ role, userId }: { role: AutoCraftRole; userId: number }) {
  const dashboard = useGetAutoCraftDashboard(undefined, { query: { enabled: role !== 'detailer', queryKey: getGetAutoCraftDashboardQueryKey() } });
  const orders = useGetAutoCraftWorkOrders();
  const health = useGetAutoCraftHealth();
  const filtered = useMemo(() => role === 'detailer' ? orders.data?.filter(o => o.employeeId === userId) : orders.data, [orders.data, role, userId]);
  const data = dashboard.data;
  if (dashboard.isError || orders.isError) return <ErrorState retry={() => { dashboard.refetch(); orders.refetch(); }} />;
  if (role === 'detailer') return <>
    <PageTitle kicker="Назначенные работы" title="Мои автомобили" detail={new Date().toLocaleDateString('ru-RU',{weekday:'long',day:'numeric',month:'long'})} action={<Link href="/orders" className="btn btn-primary" data-testid="button-dashboard-orders">Открыть заказы <ArrowRight size={16} /></Link>} />
    <div className="mb-5 grid gap-4 sm:grid-cols-3">{[
      {label:'Мои заказы',value:filtered?.length??'—',icon:CarFront},
      {label:'Пункты чек-листа',value:filtered?.reduce((n,o)=>n+o.checklistTotal,0)??'—',icon:ClipboardCheck},
      {label:'Выполнено',value:filtered?.reduce((n,o)=>n+o.checklistCompleted,0)??'—',icon:CheckCircle2}
    ].map((item,i)=><Panel key={item.label} className="p-5 fade-up" style={{animationDelay:`${i*55}ms`} as CSSProperties}><div className="flex items-center justify-between"><div><div className="text-xs text-muted-foreground">{item.label}</div><div className="stat-number mt-3">{item.value}</div></div><item.icon size={20} className="text-primary"/></div></Panel>)}</div>
    <Panel><div className="border-b border-border px-5 py-4"><div className="eyebrow">Персональный поток</div><h2 className="mt-1 font-semibold">Только ваши заказы</h2></div>{orders.isLoading?<LoadingRows/>:filtered?.length?<div className="divide-y divide-border">{filtered.map(o=><Link href={`/orders/${o.id}`} key={o.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 hover:bg-muted/50" data-testid={`row-detailer-order-${o.id}`}><div><div className="text-sm font-semibold">{o.vehicleMake} {o.vehicleModel}</div><div className="mt-1 text-xs text-muted-foreground">{o.number} · {o.plate||'номер не указан'} · {o.checklistCompleted}/{o.checklistTotal} пунктов</div></div><div className="flex items-center gap-3"><Status warm={o.status==='ready'}>{statusNames[o.status]}</Status><ArrowRight size={15}/></div></Link>)}</div>:<EmptyState title="Заказов пока нет" text="Заказы появятся после назначения вам мастером."/>}</Panel>
  </>;
   const stats = [
    {label:'Открытые заказы', value:data?.openOrders ?? '—', icon:CarFront, extra:'в текущем потоке'},
    {label:'Выручка', value:data?rub(data.revenue):'—', icon:Gauge, extra:'за выбранный период'},
    {label:'Средний чек', value:data?rub(data.averageCheck):'—', icon:Activity, extra:'по закрытым заказам'},
    {label:'Ждут согласования', value:data?.waitingApproval ?? '—', icon:Clock3, extra:`Загрузка постов ${data?.bayUtilizationPercent ?? '—'}%`}
  ];
   return <><PageTitle kicker="Смена · сегодня" title="Сервис на сегодня" detail={new Date().toLocaleDateString('ru-RU',{weekday:'long',day:'numeric',month:'long'})} action={<Link href="/orders" className="btn btn-primary" data-testid="button-dashboard-orders">Открыть заказы <ArrowRight size={16} /></Link>} />
     <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{stats.map((item,i)=><Panel key={item.label} className="p-5 fade-up" style={{animationDelay:`${i*60}ms`} as CSSProperties}><div className="flex items-start justify-between"><div><div className="text-xs text-muted-foreground">{item.label}</div><div className="stat-number mt-3">{item.value}</div></div><div className="grid h-10 w-10 place-items-center rounded-xl bg-accent text-primary"><item.icon size={18} /></div></div><div className="mt-4 text-xs text-muted-foreground">{item.extra}</div></Panel>)}</div>
    <div className="grid gap-5 xl:grid-cols-[1.35fr_.65fr]"><Panel><div className="flex items-center justify-between border-b border-border px-5 py-4"><div><div className="eyebrow">Рабочий поток</div><h2 className="mt-1 font-semibold">Заказы в работе</h2></div><span className="text-[10px] text-muted-foreground" data-testid="status-api-health">{health.data?.status==='ok'?'Система онлайн':'Статус системы'}</span><Link href="/orders" className="text-xs font-semibold text-primary" data-testid="link-active-orders">Все заказы <ArrowRight size={13} className="inline" /></Link></div>
      {orders.isLoading ? <LoadingRows /> : filtered?.length ? <div className="divide-y divide-border">{filtered.filter(o => !['completed'].includes(o.status)).slice(0,5).map(o=><Link href={`/orders/${o.id}`} key={o.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 transition hover:bg-muted/50" data-testid={`row-dashboard-order-${o.id}`}><div className="flex min-w-[220px] items-center gap-3"><div className="grid h-10 w-10 place-items-center rounded-xl bg-muted text-muted-foreground"><CarFront size={18}/></div><div><div className="text-sm font-semibold">{o.vehicleMake} {o.vehicleModel}</div><div className="mt-1 text-xs text-muted-foreground">{o.number} · {o.clientName}</div></div></div><div className="flex items-center gap-4"><Status warm={o.status==='ready'}>{statusNames[o.status]}</Status><div className="hidden text-right sm:block"><div className="text-sm font-semibold">{rub(o.total)}</div><div className="text-[11px] text-muted-foreground">{o.employeeName ?? 'Не назначен'}</div></div><ArrowRight size={15} className="text-muted-foreground"/></div></Link>)}</div> : <EmptyState title="Рабочий поток свободен" text="Новые заказы появятся здесь после регистрации автомобиля." action={<Link href="/orders" className="btn btn-quiet" data-testid="button-create-order-link">Перейти к заказам</Link>} />}</Panel>
      <Panel className="p-5">
        <div className="eyebrow">По услугам</div>
        <h2 className="mt-1 font-semibold">Что в фокусе</h2>
        {dashboard.isLoading ? (
          <div className="mt-5 space-y-3">
            <div className="skeleton h-10" />
            <div className="skeleton h-10" />
          </div>
        ) : data?.topServices?.length ? (
          <div className="mt-4 space-y-4">
            {data.topServices.slice(0, 5).map((service, index) => {
              const maxOrders = data.topServices[0]?.orderCount || 1;
              const width = Math.min(100, Math.max(12, (service.orderCount / maxOrders) * 100));
              return (
                <div key={`${service.name}-${index}`} data-testid={`metric-service-${index}`}>
                  <div className="mb-1 flex justify-between text-xs">
                    <span className="font-medium">{service.name}</span>
                    <span>{rub(service.revenue)}</span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                    <div className="h-full rounded-full bg-primary" style={{ width: `${width}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="py-9 text-center text-sm text-muted-foreground">Показатели появятся после закрытия заказов.</p>
        )}
        <div className="mt-6 rounded-xl bg-[#29312f] p-4 text-white"><div className="flex items-center gap-2 text-xs text-[#d0a17d]"><ShieldCheck size={15}/> Контроль качества</div><p className="mt-2 text-sm leading-5 text-white/75">Фиксируйте этапы и фото — клиент видит прогресс по приватной ссылке.</p><Link href="/orders" className="mt-3 inline-flex items-center gap-2 text-xs text-[#e6b997]" data-testid="link-tracking-workflow">К заказам <ArrowRight size={13}/></Link></div></Panel></div>
    <Panel className="mt-5"><div className="flex items-center gap-2 border-b border-border px-5 py-4"><Activity size={16} className="text-primary"/><h2 className="font-semibold">Недавние действия</h2></div>{dashboard.isLoading?<LoadingRows/>:data?.recentActivity?.length?<div className="divide-y divide-border">{data.recentActivity.slice(0,6).map(a=><div key={a.id} className="flex items-start gap-3 px-5 py-3" data-testid={`activity-${a.id}`}><span className="mt-1 h-2 w-2 rounded-full bg-primary/70"/><div className="flex-1"><div className="text-sm">{a.description}</div><div className="mt-1 text-xs text-muted-foreground">{a.userName} · {dateText(a.createdAt)}</div></div><span className="text-xs text-muted-foreground">{a.action}</span></div>)}</div>:<EmptyState title="Пока тихо" text="Последние изменения появятся в этой ленте."/>}</Panel>
  </>;
}

function Orders() {
  const { data: session } = useGetAutoCraftSession();
  const list = useGetAutoCraftWorkOrders();
  const bays = useGetAutoCraftBays();
  const team = useGetAutoCraftTeam();
  const create = useCreateAutoCraftWorkOrder();
  const qc = useQueryClient();
  const [search,setSearch]=useState('');
  const [createOpen,setCreateOpen]=useState(false);
  const [statusFilter,setStatusFilter]=useState<AutoCraftWorkOrderStatus|'all'>('all');
  const [form,setForm]=useState({clientName:'',clientPhone:'',vehicleMake:'',vehicleModel:'',plate:'',vehicleClass:'sedan' as AutoCraftVehicleClass,bayId:'',employeeId:'',estimatedReadyAt:''});
  const orders = useMemo(()=> (list.data??[]).filter(o=>(session?.user?.role!=='detailer'||o.employeeId===session?.user?.id)&&(!search||`${o.number} ${o.clientName} ${o.vehicleMake} ${o.vehicleModel} ${o.plate}`.toLowerCase().includes(search.toLowerCase()))&&(statusFilter==='all'||o.status===statusFilter)),[list.data,session,search,statusFilter]);
  const createOrder=(e:FormEvent)=>{e.preventDefault();create.mutate({data:{...form, bayId:form.bayId?Number(form.bayId):null,employeeId:form.employeeId?Number(form.employeeId):null,estimatedReadyAt:form.estimatedReadyAt||null}}, {onSuccess:()=>{qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrdersQueryKey()});qc.invalidateQueries({queryKey:getGetAutoCraftClientsQueryKey()});setCreateOpen(false);setForm({clientName:'',clientPhone:'',vehicleMake:'',vehicleModel:'',plate:'',vehicleClass:'sedan',bayId:'',employeeId:'',estimatedReadyAt:''});}})};
  return <><PageTitle kicker="Операционный поток" title="Заказы" detail="От приёмки до выдачи — в одном месте." action={session?.user?.role!=='detailer'?<button className="btn btn-primary" onClick={()=>setCreateOpen(!createOpen)} data-testid="button-new-order"><Plus size={16}/> Новый заказ</button>:undefined}/>
    {createOpen&&<Panel className="mb-5 p-5 fade-up"><div className="mb-4 flex items-center justify-between"><h2 className="font-semibold">Новая приёмка</h2><button onClick={()=>setCreateOpen(false)} aria-label="Закрыть" data-testid="button-close-create-order"><X size={17}/></button></div><form onSubmit={createOrder} className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {([['clientName','Клиент'],['clientPhone','Телефон'],['vehicleMake','Марка'],['vehicleModel','Модель'],['plate','Госномер']] as const).map(([key,label])=><label key={key} className="text-xs font-semibold text-muted-foreground">{label}<input className="field mt-1.5" required={key!=='plate'} value={form[key]} onChange={e=>setForm({...form,[key]:e.target.value})} data-testid={`input-order-${key}`} /></label>)}
      <label className="text-xs font-semibold text-muted-foreground">Класс автомобиля<select className="field mt-1.5" value={form.vehicleClass} onChange={e=>setForm({...form,vehicleClass:e.target.value as AutoCraftVehicleClass})} data-testid="select-order-class">{vehicleClasses.map(c=><option key={c} value={c}>{classNames[c]}</option>)}</select></label>
      <label className="text-xs font-semibold text-muted-foreground">Пост<select className="field mt-1.5" value={form.bayId} onChange={e=>setForm({...form,bayId:e.target.value})} data-testid="select-order-bay"><option value="">Без поста</option>{bays.data?.filter(b=>b.status==='active').map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select></label>
      <label className="text-xs font-semibold text-muted-foreground">Детейлер<select className="field mt-1.5" value={form.employeeId} onChange={e=>setForm({...form,employeeId:e.target.value})} data-testid="select-order-employee"><option value="">Не назначен</option>{team.data?.filter(e=>e.active&&e.role==='detailer').map(e=><option key={e.id} value={e.id}>{e.name}</option>)}</select></label>
      <label className="text-xs font-semibold text-muted-foreground">Плановая готовность<input type="datetime-local" className="field mt-1.5" value={form.estimatedReadyAt} onChange={e=>setForm({...form,estimatedReadyAt:e.target.value?new Date(e.target.value).toISOString():''})} data-testid="input-order-ready-at" /></label>
      <div className="flex items-end gap-2 sm:col-span-2 xl:col-span-4"><button className="btn btn-primary" disabled={create.isPending} data-testid="button-submit-order">{create.isPending?'Создаём…':'Создать заказ'}</button>{create.isError&&<span className="text-sm text-destructive">Не удалось создать заказ.</span>}</div>
      </form></Panel>}
    <div className="mb-4 flex flex-wrap gap-3"><div className="relative min-w-[220px] flex-1 sm:max-w-sm"><Search size={16} className="absolute left-3 top-3 text-muted-foreground"/><input className="field pl-9" placeholder="Заказ, клиент, автомобиль…" value={search} onChange={e=>setSearch(e.target.value)} aria-label="Поиск по заказам" data-testid="input-orders-search"/></div><select className="field w-auto min-w-[180px]" value={statusFilter} onChange={e=>setStatusFilter(e.target.value as AutoCraftWorkOrderStatus|'all')} aria-label="Фильтр статуса" data-testid="select-orders-status"><option value="all">Все статусы</option>{orderStatuses.map(s=><option key={s} value={s}>{statusNames[s]}</option>)}</select></div>
    {list.isLoading?<Panel><LoadingRows/></Panel>:list.isError?<ErrorState retry={()=>list.refetch()}/>:orders.length===0?<Panel><EmptyState title={search?'Ничего не найдено':'Заказов пока нет'} text={search?'Попробуйте изменить запрос или фильтр.':'Добавьте первую приёмку — она появится в рабочем потоке.'} action={session?.user?.role!=='detailer'?<button className="btn btn-primary" onClick={()=>setCreateOpen(true)} data-testid="button-empty-new-order"><Plus size={15}/> Создать заказ</button>:undefined}/></Panel>:<div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{orders.map((o,i)=><Link href={`/orders/${o.id}`} key={o.id} className="panel block p-5 transition hover:-translate-y-0.5 hover:shadow-md fade-up" style={{animationDelay:`${i*35}ms`} as CSSProperties} data-testid={`card-order-${o.id}`}><div className="flex items-start justify-between"><div><div className="eyebrow">{o.number} · {o.plate||'без номера'}</div><h2 className="display mt-2 text-lg font-semibold">{o.vehicleMake} {o.vehicleModel}</h2><p className="mt-1 text-xs text-muted-foreground">{o.clientName} · {classNames[o.vehicleClass]}</p></div><Status warm={['ready','quality_control'].includes(o.status)}>{statusNames[o.status]}</Status></div><div className="mt-5 flex items-center justify-between border-t border-border pt-4"><div><div className="text-xs text-muted-foreground">{session?.user?.role==='detailer'?'Чек-лист':'Смета'}</div><div className="mt-1 text-sm font-semibold">{session?.user?.role==='detailer'?`${o.checklistCompleted}/${o.checklistTotal} пунктов`:rub(o.total)}</div></div><div className="text-right"><div className="text-xs text-muted-foreground">Пост · мастер</div><div className="mt-1 text-sm">{o.bayName||'—'} · {o.employeeName||'Не назначен'}</div></div></div><div className="mt-4 flex items-center gap-2 text-xs text-muted-foreground"><ClipboardCheck size={14}/>{o.checklistCompleted}/{o.checklistTotal} пунктов чек-листа <span className="ml-auto">{o.trackingEnabled&&<span className="text-primary">Трекер активен</span>}</span></div></Link>)}</div>}
  </>;
}

function BlobDownload({ label, blob, testId }: { label:string; blob?:Blob; testId:string }) {
  const href = useMemo(() => blob ? URL.createObjectURL(blob) : '', [blob]);
  useEffect(() => () => { if (href) URL.revokeObjectURL(href); }, [href]);
  if(!blob) return <button type="button" className="btn btn-quiet !min-h-9 !px-3 text-xs" disabled data-testid={testId}><Download size={14}/>{label}</button>;
  return <a className="btn btn-quiet !min-h-9 !px-3 text-xs" href={href} download={`${label.toLowerCase().replace(/\s/g,'-')}.pdf`} data-testid={testId}><Download size={14}/>{label}</a>;
}

function StaffPhoto({ id, alt }: { id: number; alt: string }) {
  const photo = useGetAutoCraftPhoto(id, { query: { queryKey: getGetAutoCraftPhotoQueryKey(id) } });
  const [url, setUrl] = useState('');
  useEffect(() => {
    if (!photo.data) return;
    const next = URL.createObjectURL(photo.data);
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [photo.data]);
  return url ? <img src={url} alt={alt} className="h-36 w-full object-cover" loading="lazy" decoding="async" width={400} height={144} data-testid={`staff-photo-${id}`} /> : <div className="skeleton h-36 w-full" aria-label="Загрузка фотографии" />;
}

function OrderDetail() {
  const params=useParams<{id:string}>();
  const id=Number(params.id)||0;
  const session=useGetAutoCraftSession();
  const role=session.data?.user?.role;
  const isManager=role==='admin'||role==='advisor';
  const isDetailer=role==='detailer';
  const detail=useGetAutoCraftWorkOrder(id,{query:{enabled:id>0,queryKey:getGetAutoCraftWorkOrderQueryKey(id)}});
  const checklist=useGetAutoCraftChecklist(id,{query:{enabled:id>0,queryKey:getGetAutoCraftChecklistQueryKey(id)}});
  const services=useGetAutoCraftServices();
  const team=useGetAutoCraftTeam();
  const intakePdf=useGetAutoCraftIntakePdf(id,{query:{enabled:id>0&&isManager,queryKey:getGetAutoCraftIntakePdfQueryKey(id)}});
  const repairPdf=useGetAutoCraftRepairOrderPdf(id,{query:{enabled:id>0&&isManager,queryKey:getGetAutoCraftRepairOrderPdfQueryKey(id)}});
  const qc=useQueryClient();
  const update=useUpdateAutoCraftWorkOrder(); const saveEstimate=useSaveAutoCraftEstimate(); const saveInspection=useSaveAutoCraftInspection(); const checkItem=useUpdateAutoCraftChecklistItem(); const upload=useUploadAutoCraftPhoto(); const createTracking=useCreateAutoCraftTrackingLink();
  const [damage,setDamage]=useState<VehicleDamageMark[]>([]);
  const [documents,setDocuments]=useState<string[]>([]);
  const [conditionNotes,setConditionNotes]=useState(''); const [odometer,setOdometer]=useState(''); const [fuel,setFuel]=useState('75');
  const [discount,setDiscount]=useState('0'); const [lineName,setLineName]=useState(''); const [linePrice,setLinePrice]=useState('');
  const [trackingUrl,setTrackingUrl]=useState('');
  const [qrImageUrl,setQrImageUrl]=useState('');
  const order=detail.data;
  const checklistComplete=Boolean(checklist.data?.length&&checklist.data.every(item=>item.completed));
  const statusOptions:AutoCraftWorkOrderStatus[]=isDetailer
    ? [order?.status, ...(order?.status==='in_progress'&&checklistComplete?['quality_control' as const]:[])].filter((status):status is AutoCraftWorkOrderStatus=>Boolean(status))
    : orderStatuses;
  useEffect(()=>{if(order?.inspection){setDocuments(order.inspection.documents);setConditionNotes(order.inspection.conditionNotes);setOdometer(String(order.inspection.odometer));setFuel(String(order.inspection.fuelPercent));}},[order?.id]);
  const items:AutoCraftEstimateLineInput[]=(order?.estimate.items??[]).map(i=>({id:i.id,serviceId:i.serviceId,name:i.name,category:i.category,quantity:i.quantity,unitPrice:i.unitPrice,approvalStatus:i.approvalStatus,employeeId:i.employeeId}));
  const saveInspectionNow=()=>saveInspection.mutate({orderId:id,data:{odometer:Number(odometer||order?.odometer||0),fuelPercent:Number(fuel),conditionNotes,documents:documents as ('registration_certificate'|'insurance'|'power_of_attorney'|'service_book'|'other')[],damage:[...(order?.inspection?.damage??[]).map(({part,x,y,severity,description})=>({part,x,y,severity,description})),...damage]}}, {onSuccess:()=>{setDamage([]);qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrderQueryKey(id)});qc.invalidateQueries({queryKey:getGetAutoCraftIntakePdfQueryKey(id)});qc.invalidateQueries({queryKey:getGetAutoCraftRepairOrderPdfQueryKey(id)});}});
  const saveEstimateNow=()=>saveEstimate.mutate({orderId:id,data:{items,discountPercent:Number(discount||0)}},{onSuccess:()=>{qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrderQueryKey(id)});qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrdersQueryKey()});}});
  const addLine=()=>{if(!lineName.trim())return;const next=[...items,{name:lineName.trim(),category:'service' as const,quantity:1,unitPrice:Number(linePrice)||0,approvalStatus:'not_required' as const,employeeId:order?.employeeId??null}];saveEstimate.mutate({orderId:id,data:{items:next,discountPercent:Number(discount||order?.estimate.discountPercent||0)}},{onSuccess:()=>{qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrderQueryKey(id)});qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrdersQueryKey()});setLineName('');setLinePrice('');}});};
  const uploadFile=(e:ChangeEvent<HTMLInputElement>,category:'before'|'process'|'after')=>{const file=e.target.files?.[0];if(file)upload.mutate({orderId:id,data:{file,category}},{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrderQueryKey(id)})});};
  if(detail.isLoading)return <Panel><LoadingRows/></Panel>;
  if(detail.isError||!order)return <ErrorState retry={()=>detail.refetch()}/>;
  if(session.data?.user?.role==='detailer'&&order.employeeId!==session.data.user.id)return <Panel><EmptyState title="Заказ не назначен вам" text="В персональном рабочем потоке доступны только ваши автомобили." action={<Link href="/orders" className="btn btn-quiet" data-testid="button-return-my-orders">К моим заказам</Link>}/></Panel>;
  return <><Link href="/orders" className="mb-5 inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground" data-testid="link-back-orders"><ArrowLeft size={15}/> Все заказы</Link>
    <PageTitle kicker={`${order.number} · ${order.plate||'госномер не указан'}`} title={`${order.vehicleMake} ${order.vehicleModel}`} detail={`${order.clientName} · ${order.clientPhone||'телефон не указан'} · ${classNames[order.vehicleClass]}`} action={<div className="flex flex-wrap gap-2"><select aria-label="Статус заказа" className="field w-auto min-w-[148px]" value={order.status} onChange={e=>update.mutate({orderId:id,data:{status:e.target.value as AutoCraftWorkOrderStatus}},{onSuccess:()=>{qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrderQueryKey(id)});qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrdersQueryKey()});}})} data-testid="select-order-status">{statusOptions.map(s=><option key={s} value={s}>{statusNames[s]}</option>)}</select>{isManager&&<><BlobDownload label="Акт приёмки" blob={intakePdf.data} testId="download-intake-pdf"/><BlobDownload label="Заказ-наряд" blob={repairPdf.data} testId="download-repair-pdf"/></>}</div>}/>
    {update.isError&&<div role="alert" className="mb-4 text-sm text-destructive">Не удалось обновить статус заказа.</div>}
    <div className={`mb-5 grid gap-4 ${isManager?'lg:grid-cols-[1.15fr_.85fr]':''}`}>
      <Panel className="p-5"><div className="mb-4 flex items-center justify-between"><div><div className="eyebrow">Приёмка автомобиля</div><h2 className="mt-1 font-semibold">Осмотр и состояние</h2></div><span className="text-xs text-muted-foreground">{dateText(order.createdAt)}</span></div>
        <div className="grid gap-3 sm:grid-cols-3"><label className="text-xs text-muted-foreground">Пробег, км<input className="field mt-1.5" type="number" value={odometer||order.odometer||''} onChange={e=>setOdometer(e.target.value)} data-testid="input-odometer"/></label><label className="text-xs text-muted-foreground">Топливо, %<input className="field mt-1.5" type="number" min="0" max="100" value={fuel} onChange={e=>setFuel(e.target.value)} data-testid="input-fuel"/></label><label className="text-xs text-muted-foreground">Примечание<input className="field mt-1.5" value={conditionNotes||order.inspection?.conditionNotes||''} onChange={e=>setConditionNotes(e.target.value)} placeholder="Состояние кузова, салона…" data-testid="input-condition-notes"/></label></div>
        <div className="mt-3"><div className="mb-2 text-xs font-semibold text-muted-foreground">Документы при приёмке</div><div className="flex flex-wrap gap-2">{Object.entries({registration_certificate:'СТС',insurance:'Полис',power_of_attorney:'Доверенность',service_book:'Сервисная книжка',other:'Другое'}).map(([key,label])=><label key={key} className="flex items-center gap-1.5 rounded-lg border border-border px-2.5 py-2 text-xs"><input type="checkbox" checked={documents.includes(key)} onChange={e=>setDocuments(e.target.checked?[...documents,key]:documents.filter(d=>d!==key))} data-testid={`checkbox-document-${key}`}/>{label}</label>)}</div></div>
        <div className="mt-5 rounded-xl bg-muted/55 p-4">
          <div className="mb-3 flex items-center justify-between">
            <div><div className="eyebrow">Карта повреждений</div><p className="mt-1 text-xs text-muted-foreground">Отметки сохраняются в осмотре и PDF-актах.</p></div>
            <span className="text-xs text-muted-foreground" data-testid="text-damage-count">{damage.length+(order.inspection?.damage.length??0)} отметок</span>
          </div>
          <VehicleDamageMap
            savedDamage={order.inspection?.damage??[]}
            newDamage={damage}
            onAdd={(mark)=>setDamage(current=>[...current,mark])}
            onChange={(index,mark)=>setDamage(current=>current.map((entry,i)=>i===index?mark:entry))}
            onRemove={(index)=>setDamage(current=>current.filter((_,i)=>i!==index))}
          />
        </div><div className="mt-4 flex flex-wrap items-center justify-between gap-3"><span className="text-xs text-muted-foreground">Состояние фиксируется в электронной карте заказа.</span><button onClick={saveInspectionNow} disabled={saveInspection.isPending} className="btn btn-primary" data-testid="button-save-inspection">{saveInspection.isPending?'Сохраняем…':'Сохранить осмотр'}</button></div>{saveInspection.isError&&<p className="mt-2 text-xs text-destructive">Осмотр не сохранён. Повторите попытку.</p>}</Panel>
      {isManager&&<Panel className="p-5"><div className="eyebrow">Расчёт работ</div><div className="mt-1 flex items-center justify-between"><h2 className="font-semibold">Предварительная смета</h2><span className="text-xs text-muted-foreground">{order.estimate.items.length} позиции</span></div>
        <div className="mt-4 space-y-2">{order.estimate.items.map(line=><div key={line.id} className="flex items-center justify-between gap-3 rounded-lg bg-muted/50 px-3 py-2.5" data-testid={`estimate-line-${line.id}`}><div className="min-w-0"><div className="truncate text-sm font-medium">{line.name}</div><div className="mt-0.5 text-[11px] text-muted-foreground">{line.quantity} × {rub(line.unitPrice)}{line.employeeName?` · ${line.employeeName}`:''}</div></div><div className="text-right"><div className="text-sm font-semibold">{rub(line.subtotal)}</div><div className="text-[10px] text-muted-foreground">{line.approvalStatus==='pending'?'Ждёт согласования':line.approvalStatus==='approved'?'Согласовано':''}</div></div></div>)}
          {!order.estimate.items.length&&<p className="py-4 text-center text-sm text-muted-foreground">Добавьте первую позицию из прайс-листа.</p>}</div>
        <div className="mt-3 grid grid-cols-[1fr_110px_auto] gap-2"><select className="field" value="" aria-label="Добавить услугу из каталога" onChange={e=>{const s=services.data?.find(v=>String(v.id)===e.target.value);if(s){setLineName(s.name);setLinePrice(String(s.basePrice));}}} data-testid="select-estimate-service"><option value="">Услуга из каталога</option>{services.data?.filter(s=>s.active).map(s=><option key={s.id} value={s.id}>{s.name} · {rub(s.basePrice)}</option>)}</select><input className="field" placeholder="Цена" type="number" value={linePrice} onChange={e=>setLinePrice(e.target.value)} aria-label="Цена услуги" data-testid="input-estimate-price"/><button className="btn btn-quiet !px-3" onClick={addLine} aria-label="Добавить позицию" data-testid="button-add-estimate-line"><Plus size={16}/></button></div>
        <input className="field mt-2" placeholder="Название дополнительной работы" value={lineName} onChange={e=>setLineName(e.target.value)} aria-label="Название позиции" data-testid="input-estimate-name"/>
        <div className="mt-4 grid grid-cols-2 gap-3"><label className="text-xs text-muted-foreground">Скидка, %<input className="field mt-1.5" type="number" min="0" max="100" value={discount} onChange={e=>setDiscount(e.target.value)} data-testid="input-estimate-discount"/></label><label className="text-xs text-muted-foreground">Механик<select className="field mt-1.5" value="" onChange={e=>update.mutate({orderId:id,data:{employeeId:e.target.value?Number(e.target.value):null}},{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrderQueryKey(id)})})} data-testid="select-estimate-mechanic"><option value="">{order.employeeName||'Назначить мастера'}</option>{team.data?.filter(t=>t.active&&t.role==='detailer').map(t=><option key={t.id} value={t.id}>{t.name} · {t.commissionRate}%</option>)}</select></label></div>
        <div className="mt-4 space-y-2 border-t border-border pt-4 text-sm"><div className="flex justify-between text-muted-foreground"><span>Подытог</span><span>{rub(order.estimate.subtotal)}</span></div><div className="flex justify-between text-muted-foreground"><span>Скидка</span><span>− {rub(order.estimate.discountAmount)}</span></div><div className="flex justify-between text-base font-semibold"><span>Итого</span><span>{rub(order.estimate.total)}</span></div><div className="flex justify-between text-xs text-muted-foreground"><span>Оплата мастеру</span><span>{rub(order.estimate.mechanicPay)}</span></div></div>
        <div className="mt-4 flex gap-2"><button onClick={saveEstimateNow} disabled={saveEstimate.isPending} className="btn btn-primary flex-1" data-testid="button-save-estimate">{saveEstimate.isPending?'Сохраняем…':'Сохранить смету'}</button></div>{saveEstimate.isError&&<p className="mt-2 text-xs text-destructive">Не удалось сохранить смету.</p>}</Panel>}
    </div>
    <div className="grid gap-4 xl:grid-cols-[.9fr_1.1fr]">
      <Panel className="p-5"><div className="flex items-center justify-between"><div><div className="eyebrow">Контроль процесса</div><h2 className="mt-1 font-semibold">Чек-лист работ</h2></div><Status>{checklist.data?.filter(i=>i.completed).length??0}/{checklist.data?.length??0}</Status></div>{checklist.isLoading?<div className="mt-4"><LoadingRows/></div>:checklist.isError?<button onClick={()=>checklist.refetch()} className="mt-4 btn btn-quiet" data-testid="button-retry-checklist">Повторить загрузку</button>:checklist.data?.length?<div className="mt-4 divide-y divide-border">{checklist.data.map(item=><label key={item.id} className="flex cursor-pointer items-center gap-3 py-3 text-sm" data-testid={`checklist-item-${item.id}`}><input type="checkbox" checked={item.completed} onChange={e=>checkItem.mutate({orderId:id,itemId:item.id,data:{completed:e.target.checked}},{onSuccess:()=>{qc.invalidateQueries({queryKey:getGetAutoCraftChecklistQueryKey(id)});qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrderQueryKey(id)});}})} className="h-4 w-4 accent-[#9b603b]" data-testid={`checkbox-checklist-${item.id}`}/><span className={item.completed?'text-muted-foreground line-through':''}>{item.label}</span>{item.completed&&<span className="ml-auto text-[10px] text-muted-foreground">{item.completedBy||'Выполнено'}</span>}</label>)}</div>:<EmptyState title="Чек-лист пуст" text="Пункты появятся после настройки заказа."/>}</Panel>
      <Panel className="p-5"><div className="flex flex-wrap items-start justify-between gap-3"><div><div className="eyebrow">Фотоотчёт</div><h2 className="mt-1 font-semibold">До · процесс · результат</h2></div><div className="flex gap-2">{(['before','process','after'] as const).map(cat=><label key={cat} className="btn btn-quiet !min-h-9 !px-3 text-xs cursor-pointer" data-testid={`upload-label-${cat}`}><Camera size={14}/>{{before:'До',process:'Процесс',after:'После'}[cat]}<input type="file" accept="image/*" className="sr-only" onChange={e=>uploadFile(e,cat)} data-testid={`input-photo-${cat}`}/></label>)}</div></div>{upload.isPending&&<div className="mt-3 rounded-lg bg-accent px-3 py-2 text-xs">Загружаем фото…</div>}{upload.isError&&<div className="mt-3 text-xs text-destructive">Фото не загружено. Проверьте файл и повторите.</div>}
        {order.photos.length?<div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">{order.photos.map(photo=><figure key={photo.id} className="overflow-hidden rounded-xl bg-muted" data-testid={`photo-${photo.id}`}><StaffPhoto id={photo.id} alt={`${photo.category} — ${photo.fileName}`}/><figcaption className="px-3 py-2 text-xs"><span className="font-semibold">{({before:'До',process:'Процесс',after:'После',damage:'Повреждение'} as Record<string,string>)[photo.category]}</span><span className="block truncate text-muted-foreground">{dateText(photo.createdAt)}</span></figcaption></figure>)}</div>:<div className="mt-4 grid grid-cols-3 gap-2"><div className="rounded-lg border border-dashed border-border px-2 py-7 text-center text-xs text-muted-foreground">Нет фото «до»</div><div className="rounded-lg border border-dashed border-border px-2 py-7 text-center text-xs text-muted-foreground">Нет фото процесса</div><div className="rounded-lg border border-dashed border-border px-2 py-7 text-center text-xs text-muted-foreground">Нет фото результата</div></div>}
      </Panel>
    </div>
    {isManager&&<Panel className="mt-4 flex flex-wrap items-center justify-between gap-4 p-5">
      <div><div className="eyebrow">Для клиента</div><h2 className="mt-1 font-semibold">Приватный трекер заказа</h2><p className="mt-1 text-xs text-muted-foreground">Клиент увидит статус, смету и разрешённые фото. Ссылка не открывает внутренние данные.</p>{trackingUrl&&<a href={trackingUrl} target="_blank" rel="noreferrer" className="mt-2 inline-block break-all text-xs text-primary underline" data-testid="link-generated-tracker">{trackingUrl}</a>}</div>
      <div className="flex flex-wrap items-center gap-3">
        {qrImageUrl&&<div className="flex items-center gap-3 rounded-xl border border-border p-2"><img src={qrImageUrl} alt="QR-код приватной ссылки на заказ" className="h-20 w-20" loading="lazy" decoding="async" width={80} height={80} data-testid="image-tracking-qr"/><a href={qrImageUrl} download={`autocraft-${order.number}.png`} className="text-xs font-semibold text-primary underline" data-testid="download-tracking-qr">Скачать QR</a></div>}
        <button onClick={()=>createTracking.mutate({orderId:id},{onSuccess:link=>{setTrackingUrl(link.url);setQrImageUrl(link.qrImageUrl);qc.invalidateQueries({queryKey:getGetAutoCraftWorkOrderQueryKey(id)});}})} disabled={createTracking.isPending} className="btn btn-primary" data-testid="button-create-tracking"><QrCode size={16}/>{createTracking.isPending?'Создаём…':'Создать / обновить ссылку'}</button>
      </div>
      {createTracking.isError&&<p className="w-full text-xs text-destructive">Ссылку создать не удалось.</p>}
    </Panel>}
  </>;
}

function Appointments() {
  const list=useGetAutoCraftAppointments(); const update=useUpdateAutoCraftAppointment(); const qc=useQueryClient();
  const labels:Record<string,string>={new:'Новая',contacted:'Связались',scheduled:'Записан',declined:'Отклонена'};
  return <><PageTitle kicker="Планирование" title="Записи клиентов" detail="Заявки на обслуживание и подтверждённые визиты." action={<Link href="/public" className="btn btn-quiet" data-testid="button-booking-public"><ExternalLink size={15}/> Открыть форму записи</Link>}/>
     <Panel>{list.isLoading?<LoadingRows/>:list.isError?<ErrorState retry={()=>list.refetch()}/>:list.data?.length?<div className="table-wrap"><table><thead><tr><th>Клиент</th><th>Автомобиль</th><th>Услуга</th><th>Желаемое время</th><th>Статус</th><th>Изменить статус</th></tr></thead><tbody>{list.data.map(a=><tr key={a.id} data-testid={`row-appointment-${a.id}`}><td><div className="font-semibold">{a.name}</div><div className="mt-1 text-xs text-muted-foreground">{a.phone}</div></td><td>{a.vehicleMake} {a.vehicleModel}<div className="mt-1 text-xs text-muted-foreground">{classNames[a.vehicleClass]}</div></td><td>{a.serviceName||'Не выбрана'}</td><td>{dateText(a.desiredAt)}</td><td><Status warm={a.status==='scheduled'}>{labels[a.status]||a.status}</Status></td><td><select className="field min-w-[140px]" value={a.status} aria-label={`Статус записи ${a.name}`} onChange={e=>update.mutate({data:{status:e.target.value as 'new'|'contacted'|'scheduled'|'declined'},params:{appointmentId:a.id}},{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftAppointmentsQueryKey()})})} data-testid={`select-appointment-status-${a.id}`}>{Object.entries(labels).map(([value,label])=><option value={value} key={value}>{label}</option>)}</select></td></tr>)}</tbody></table></div>:<EmptyState title="Записей нет" text="Новые заявки с клиентской страницы появятся здесь." action={<Link href="/public" className="btn btn-primary" data-testid="button-empty-booking">Посмотреть клиентскую форму</Link>}/>}</Panel>
  </>;
}

function Clients() {
  const list=useGetAutoCraftClients(); const create=useCreateAutoCraftClient(); const qc=useQueryClient();
  const [query,setQuery]=useState(''); const [open,setOpen]=useState(false);
  const [v,setV]=useState({name:'',phone:'',email:'',vehicleMake:'',vehicleModel:'',plate:'',vehicleClass:'sedan' as AutoCraftVehicleClass});
  const filtered=(list.data??[]).filter(c=>`${c.name} ${c.phone} ${c.email??''}`.toLowerCase().includes(query.toLowerCase()));
  const submit=(e:FormEvent)=>{e.preventDefault();create.mutate({data:{...v,email:v.email||null}},{onSuccess:()=>{qc.invalidateQueries({queryKey:getGetAutoCraftClientsQueryKey()});setOpen(false);setV({name:'',phone:'',email:'',vehicleMake:'',vehicleModel:'',plate:'',vehicleClass:'sedan'});}})};
  return <><PageTitle kicker="Связи и история" title="Клиенты" detail="Клиентская база и автомобили в гараже." action={<button className="btn btn-primary" onClick={()=>setOpen(!open)} data-testid="button-new-client"><Plus size={16}/> Добавить клиента</button>}/>
    {open&&<Panel className="mb-5 p-5"><h2 className="mb-4 font-semibold">Новый клиент и автомобиль</h2><form onSubmit={submit} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{([['name','Имя клиента'],['phone','Телефон'],['email','Электронная почта'],['vehicleMake','Марка'],['vehicleModel','Модель'],['plate','Госномер']] as const).map(([k,l])=><label key={k} className="text-xs font-semibold text-muted-foreground">{l}<input className="field mt-1.5" required={k!=='email'&&k!=='plate'} value={v[k]} onChange={e=>setV({...v,[k]:e.target.value})} data-testid={`input-client-${k}`}/></label>)}<label className="text-xs font-semibold text-muted-foreground">Класс<select className="field mt-1.5" value={v.vehicleClass} onChange={e=>setV({...v,vehicleClass:e.target.value as AutoCraftVehicleClass})} data-testid="select-client-class">{vehicleClasses.map(c=><option value={c} key={c}>{classNames[c]}</option>)}</select></label><div className="flex items-end gap-2"><button className="btn btn-primary" disabled={create.isPending} data-testid="button-save-client">{create.isPending?'Сохраняем…':'Сохранить'}</button><button type="button" className="btn btn-quiet" onClick={()=>setOpen(false)} data-testid="button-cancel-client">Отмена</button></div></form>{create.isError&&<p className="mt-3 text-sm text-destructive">Клиента сохранить не удалось.</p>}</Panel>}
    <div className="mb-4 relative max-w-sm"><Search size={16} className="absolute left-3 top-3 text-muted-foreground"/><input className="field pl-9" placeholder="Имя, телефон, почта…" value={query} onChange={e=>setQuery(e.target.value)} aria-label="Поиск клиентов" data-testid="input-clients-search"/></div>
    <Panel>{list.isLoading?<LoadingRows/>:list.isError?<ErrorState retry={()=>list.refetch()}/>:filtered.length?<div className="table-wrap"><table><thead><tr><th>Клиент</th><th>Контакты</th><th>Автомобилей</th><th>Последний визит</th><th></th></tr></thead><tbody>{filtered.map(c=><tr key={c.id} data-testid={`row-client-${c.id}`}><td><Link href={`/clients/${c.id}`} className="font-semibold hover:text-primary" data-testid={`link-client-${c.id}`}>{c.name}</Link></td><td>{c.phone}<div className="mt-1 text-xs text-muted-foreground">{c.email||'—'}</div></td><td>{c.vehicleCount}</td><td>{shortDate(c.lastVisitAt)}</td><td><Link href={`/clients/${c.id}`} className="btn btn-quiet !min-h-8 !px-3 text-xs" data-testid={`button-client-detail-${c.id}`}>Карточка <ArrowRight size={13}/></Link></td></tr>)}</tbody></table></div>:<EmptyState title={query?'Совпадений нет':'Клиентская база пока пуста'} text={query?'Проверьте написание или попробуйте телефон.':'Добавьте клиента при первом обращении или зарегистрируйте автомобиль на приёмке.'} action={<button className="btn btn-primary" onClick={()=>setOpen(true)} data-testid="button-empty-client">Добавить клиента</button>}/>}</Panel>
  </>;
}

function ClientDetail() {
  const p=useParams<{id:string}>(); const id=Number(p.id)||0;
  const detail=useGetAutoCraftClient(id,{query:{enabled:id>0,queryKey:getGetAutoCraftClientQueryKey(id)}});
  if(detail.isLoading)return <Panel><LoadingRows/></Panel>;
  if(detail.isError||!detail.data)return <ErrorState retry={()=>detail.refetch()}/>;
  const {client,vehicles,serviceHistory}=detail.data;
  return <><Link href="/clients" className="mb-5 inline-flex items-center gap-2 text-sm text-muted-foreground" data-testid="link-back-clients"><ArrowLeft size={15}/> Клиенты</Link><PageTitle kicker="Карточка клиента" title={client.name} detail={`${client.phone}${client.email?` · ${client.email}`:''}`} action={<a href={`tel:${client.phone}`} className="btn btn-primary" data-testid="button-call-client"><Phone size={15}/> Позвонить</a>}/>
    <div className="grid gap-5 lg:grid-cols-[.75fr_1.25fr]"><Panel className="p-5"><div className="flex items-center gap-3"><div className="grid h-12 w-12 place-items-center rounded-full bg-accent text-primary"><Users size={20}/></div><div><div className="eyebrow">Профиль</div><h2 className="font-semibold">{client.name}</h2></div></div><div className="mt-5 divide-y divide-border text-sm"><div className="flex justify-between py-3"><span className="text-muted-foreground">Телефон</span><a href={`tel:${client.phone}`} className="font-semibold">{client.phone}</a></div><div className="flex justify-between py-3"><span className="text-muted-foreground">Автомобилей</span><span>{vehicles.length}</span></div><div className="flex justify-between py-3"><span className="text-muted-foreground">Последний визит</span><span>{shortDate(client.lastVisitAt)}</span></div></div></Panel>
      <Panel><div className="border-b border-border px-5 py-4"><div className="eyebrow">Гараж</div><h2 className="mt-1 font-semibold">Автомобили клиента</h2></div>{vehicles.length?<div className="grid gap-3 p-5 sm:grid-cols-2">{vehicles.map(v=><div key={v.id} className="rounded-xl bg-muted/50 p-4" data-testid={`vehicle-${v.id}`}><div className="flex items-center gap-2"><CarFront size={17} className="text-primary"/><b>{v.make} {v.model}</b></div><div className="mt-2 text-xs text-muted-foreground">{v.plate||'Госномер не указан'} · {classNames[v.vehicleClass]}</div><div className="mt-3 flex justify-between text-xs"><span>Пробег</span><span>{v.odometer?`${new Intl.NumberFormat('ru-RU').format(v.odometer)} км`:'—'}</span></div><div className="mt-1 flex justify-between text-xs"><span>Последний визит</span><span>{shortDate(v.lastVisitAt)}</span></div></div>)}</div>:<EmptyState title="Гараж пуст" text="Добавьте автомобиль во время следующей записи."/>}</Panel></div>
    <Panel className="mt-5"><div className="border-b border-border px-5 py-4"><div className="eyebrow">История обслуживания</div><h2 className="mt-1 font-semibold">Визиты и выполненные работы</h2></div>{serviceHistory.length?<div className="table-wrap"><table><thead><tr><th>Заказ</th><th>Дата</th><th>Автомобиль</th><th>Работы</th><th>Итого</th></tr></thead><tbody>{serviceHistory.map(item=><tr key={item.id} data-testid={`history-${item.id}`}><td className="font-semibold">{item.orderNumber}</td><td>{shortDate(item.completedAt)}</td><td>{item.vehicle}</td><td>{item.services.join(', ')||'—'}</td><td className="font-semibold">{rub(item.total)}</td></tr>)}</tbody></table></div>:<EmptyState title="История появится после первого визита" text="Все завершённые заказы будут собраны в этой карточке."/>}</Panel>
  </>;
}

function Reminders() {
  const reminders=useGetAutoCraftReminders(); const [copied,setCopied]=useState<number|null>(null);
  return <><PageTitle kicker="Возврат клиентов" title="Напоминания" detail="Готовые сообщения для отправки в удобном канале."/>
    {reminders.isLoading?<Panel><LoadingRows/></Panel>:reminders.isError?<ErrorState retry={()=>reminders.refetch()}/>:reminders.data?.length?<div className="grid gap-4 lg:grid-cols-2">{reminders.data.map(r=><Panel key={r.id} className="p-5" data-testid={`card-reminder-${r.id}`}><div className="flex items-start justify-between gap-3"><div><div className="eyebrow">{r.reason}</div><h2 className="mt-1 font-semibold">{r.clientName}</h2><div className="mt-1 text-xs text-muted-foreground">{r.vehicle} · {r.phone}</div></div><Status warm>{shortDate(r.dueAt)}</Status></div><div className="mt-4 rounded-xl bg-muted/60 p-4 text-sm leading-6">{r.message}</div><div className="mt-3 flex items-center justify-between"><a href={`https://wa.me/${r.phone.replace(/\D/g,'')}?text=${encodeURIComponent(r.message)}`} target="_blank" rel="noreferrer" className="btn btn-primary !min-h-9 !px-3 text-xs" data-testid={`button-whatsapp-${r.id}`}><MessageCircle size={14}/> Открыть WhatsApp</a><button className="btn btn-quiet !min-h-9 !px-3 text-xs" onClick={async()=>{await navigator.clipboard.writeText(r.message);setCopied(r.id);}} data-testid={`button-copy-reminder-${r.id}`}><Copy size={14}/>{copied===r.id?'Скопировано':'Копировать текст'}</button></div></Panel>)}</div>:<Panel><EmptyState title="Напоминаний нет" text="Когда появятся клиенты с плановым обслуживанием, тексты будут собраны здесь."/></Panel>}
  </>;
}

function Services() {
  const list=useGetAutoCraftServices(); const create=useCreateAutoCraftService(); const update=useUpdateAutoCraftService(); const qc=useQueryClient();
  const [open,setOpen]=useState(false); const [editing,setEditing]=useState<number|null>(null);
  const [form,setForm]=useState({name:'',category:'detailing' as AutoCraftServiceCategory,description:'',basePrice:'',durationMinutes:'60',adjustments:['0','0','0','0','0'],active:true});
  const reset=()=>{setForm({name:'',category:'detailing',description:'',basePrice:'',durationMinutes:'60',adjustments:['0','0','0','0','0'],active:true});setEditing(null);setOpen(false);};
  const submit=(e:FormEvent)=>{e.preventDefault();const classAdjustments=Object.fromEntries(vehicleClasses.map((c,i)=>[c,Number(form.adjustments[i]||0)]));const data={name:form.name,category:form.category,description:form.description,basePrice:Number(form.basePrice),classAdjustments,durationMinutes:Number(form.durationMinutes),active:form.active};const success=()=>{qc.invalidateQueries({queryKey:getGetAutoCraftServicesQueryKey()});reset();};if(editing)update.mutate({serviceId:editing,data},{onSuccess:success});else create.mutate({data},{onSuccess:success});};
  const beginEdit=(s:NonNullable<typeof list.data>[number])=>{setEditing(s.id);setForm({name:s.name,category:s.category,description:s.description,basePrice:String(s.basePrice),durationMinutes:String(s.durationMinutes),adjustments:vehicleClasses.map(c=>String(s.classAdjustments[c]??0)),active:s.active});setOpen(true);};
  return <><PageTitle kicker="Каталог работ" title="Услуги и цены" detail="Базовая стоимость, поправка по классу и норматив времени." action={<button className="btn btn-primary" onClick={()=>{reset();setOpen(true);}} data-testid="button-new-service"><Plus size={16}/> Новая услуга</button>}/>
    {open&&<Panel className="mb-5 p-5"><h2 className="mb-4 font-semibold">{editing?'Редактировать услугу':'Новая услуга'}</h2><form onSubmit={submit} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><label className="text-xs font-semibold text-muted-foreground">Название<input required className="field mt-1.5" value={form.name} onChange={e=>setForm({...form,name:e.target.value})} data-testid="input-service-name"/></label><label className="text-xs font-semibold text-muted-foreground">Раздел<select className="field mt-1.5" value={form.category} onChange={e=>setForm({...form,category:e.target.value as AutoCraftServiceCategory})} data-testid="select-service-category">{Object.entries(categoryNames).map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label><label className="text-xs font-semibold text-muted-foreground">Базовая цена<input type="number" min="0" required className="field mt-1.5" value={form.basePrice} onChange={e=>setForm({...form,basePrice:e.target.value})} data-testid="input-service-price"/></label><label className="text-xs font-semibold text-muted-foreground">Длительность, мин<input type="number" min="1" required className="field mt-1.5" value={form.durationMinutes} onChange={e=>setForm({...form,durationMinutes:e.target.value})} data-testid="input-service-duration"/></label><label className="text-xs font-semibold text-muted-foreground sm:col-span-2">Описание<input className="field mt-1.5" value={form.description} onChange={e=>setForm({...form,description:e.target.value})} data-testid="input-service-description"/></label><div className="sm:col-span-2"><div className="mb-2 text-xs font-semibold text-muted-foreground">Поправка к цене по классу, ₽</div><div className="grid grid-cols-5 gap-2">{vehicleClasses.map((c,i)=><label key={c} className="text-[10px] text-muted-foreground">{classNames[c]}<input className="field mt-1 px-2" type="number" value={form.adjustments[i]} onChange={e=>{const next=[...form.adjustments];next[i]=e.target.value;setForm({...form,adjustments:next});}} data-testid={`input-adjustment-${c}`}/></label>)}</div></div><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.active} onChange={e=>setForm({...form,active:e.target.checked})} data-testid="checkbox-service-active"/> Показывать в прайсе</label><div className="flex gap-2"><button className="btn btn-primary" disabled={create.isPending||update.isPending} data-testid="button-save-service">{create.isPending||update.isPending?'Сохраняем…':'Сохранить'}</button><button type="button" className="btn btn-quiet" onClick={reset} data-testid="button-cancel-service">Отмена</button></div></form>{(create.isError||update.isError)&&<p className="mt-3 text-sm text-destructive">Не удалось сохранить услугу.</p>}</Panel>}
    <Panel>{list.isLoading?<LoadingRows/>:list.isError?<ErrorState retry={()=>list.refetch()}/>:list.data?.length?<div className="table-wrap"><table><thead><tr><th>Услуга</th><th>Раздел</th><th>База</th><th>Длительность</th><th>Статус</th><th></th></tr></thead><tbody>{list.data.map(s=><tr key={s.id} data-testid={`row-service-${s.id}`}><td><div className="font-semibold">{s.name}</div><div className="mt-1 max-w-sm text-xs text-muted-foreground">{s.description}</div></td><td>{categoryNames[s.category]}</td><td className="font-semibold">{rub(s.basePrice)}</td><td>{s.durationMinutes} мин</td><td><Status warm={s.active}>{s.active?'Активна':'Скрыта'}</Status></td><td><button className="btn btn-quiet !min-h-8 !px-3 text-xs" onClick={()=>beginEdit(s)} data-testid={`button-edit-service-${s.id}`}>Изменить</button> <button className="btn btn-quiet !min-h-8 !px-3 text-xs" onClick={()=>update.mutate({serviceId:s.id,data:{active:!s.active}},{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftServicesQueryKey()})})} data-testid={`button-toggle-service-${s.id}`}>{s.active?'Скрыть':'Показать'}</button></td></tr>)}</tbody></table></div>:<EmptyState title="Каталог пуст" text="Добавьте услуги — они станут доступны при расчёте и онлайн-записи." action={<button className="btn btn-primary" onClick={()=>setOpen(true)} data-testid="button-empty-service">Добавить услугу</button>}/>}</Panel>
  </>;
}

function Team() {
  const list=useGetAutoCraftTeam(); const create=useCreateAutoCraftEmployee(); const update=useUpdateAutoCraftEmployee(); const qc=useQueryClient();
  const [open,setOpen]=useState(false); const [form,setForm]=useState({name:'',email:'',role:'detailer' as AutoCraftRole,phone:'',specialization:'',commissionRate:'30'});
  const submit=(e:FormEvent)=>{e.preventDefault();create.mutate({data:{...form,commissionRate:Number(form.commissionRate),active:true}},{onSuccess:()=>{qc.invalidateQueries({queryKey:getGetAutoCraftTeamQueryKey()});setOpen(false);setForm({name:'',email:'',role:'detailer',phone:'',specialization:'',commissionRate:'30'});}})};
  return <><PageTitle kicker="Люди и доступы" title="Команда" detail="Роли, специализация и процент оплаты мастеру." action={<button className="btn btn-primary" onClick={()=>setOpen(!open)} data-testid="button-new-employee"><Plus size={16}/> Добавить сотрудника</button>}/>
    {open&&<Panel className="mb-5 p-5"><h2 className="mb-4 font-semibold">Новый сотрудник</h2><form onSubmit={submit} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{([['name','Имя'],['email','Email'],['phone','Телефон'],['specialization','Специализация']] as const).map(([k,l])=><label key={k} className="text-xs font-semibold text-muted-foreground">{l}<input className="field mt-1.5" required={k==='name'} value={form[k]} onChange={e=>setForm({...form,[k]:e.target.value})} data-testid={`input-team-${k}`}/></label>)}<label className="text-xs font-semibold text-muted-foreground">Роль<select className="field mt-1.5" value={form.role} onChange={e=>setForm({...form,role:e.target.value as AutoCraftRole})} data-testid="select-team-role">{Object.entries(roleName).map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label><label className="text-xs font-semibold text-muted-foreground">Процент оплаты, %<input type="number" min="0" max="100" className="field mt-1.5" value={form.commissionRate} onChange={e=>setForm({...form,commissionRate:e.target.value})} data-testid="input-team-commission"/></label><div className="flex items-end gap-2"><button className="btn btn-primary" disabled={create.isPending} data-testid="button-save-employee">{create.isPending?'Сохраняем…':'Добавить'}</button><button type="button" className="btn btn-quiet" onClick={()=>setOpen(false)} data-testid="button-cancel-employee">Отмена</button></div></form>{create.isError&&<p className="mt-2 text-sm text-destructive">Не удалось добавить сотрудника.</p>}</Panel>}
    <Panel>{list.isLoading?<LoadingRows/>:list.isError?<ErrorState retry={()=>list.refetch()}/>:list.data?.length?<div className="table-wrap"><table><thead><tr><th>Сотрудник</th><th>Роль</th><th>Специализация</th><th>Оплата мастера</th><th>Доступ</th></tr></thead><tbody>{list.data.map(e=><tr key={e.id} data-testid={`row-employee-${e.id}`}><td><div className="flex items-center gap-3"><div className="grid h-9 w-9 place-items-center rounded-full bg-accent text-xs font-bold text-accent-foreground">{e.name.split(' ').map(n=>n[0]).join('').slice(0,2)}</div><div><div className="font-semibold">{e.name}</div><div className="text-xs text-muted-foreground">{e.email||e.phone}</div></div></div></td><td>{roleName[e.role]}</td><td>{e.specialization||'—'}</td><td><label className="flex items-center gap-2"><input type="number" className="field !min-h-9 w-20" min="0" max="100" defaultValue={e.commissionRate} aria-label={`Процент оплаты ${e.name}`} onBlur={ev=>{const value=Number(ev.target.value);if(value!==e.commissionRate)update.mutate({employeeId:e.id,data:{commissionRate:value}},{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftTeamQueryKey()})});}} data-testid={`input-commission-${e.id}/>`}/> %</label></td><td><button className={`btn !min-h-8 !px-3 text-xs ${e.active?'btn-quiet':'btn-primary'}`} onClick={()=>update.mutate({employeeId:e.id,data:{active:!e.active}},{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftTeamQueryKey()})})} data-testid={`button-toggle-employee-${e.id}`}>{e.active?'Активен':'Отключён'}</button></td></tr>)}</tbody></table></div>:<EmptyState title="Команда ещё не настроена" text="Добавьте сотрудников и укажите долю вознаграждения." action={<button className="btn btn-primary" onClick={()=>setOpen(true)} data-testid="button-empty-employee">Добавить сотрудника</button>}/>}</Panel>
  </>;
}

function Bays() {
  const list=useGetAutoCraftBays(); const create=useCreateAutoCraftBay(); const update=useUpdateAutoCraftBay(); const qc=useQueryClient();
  const [open,setOpen]=useState(false); const [name,setName]=useState(''); const [type,setType]=useState('Детейлинг');
  const submit=(e:FormEvent)=>{e.preventDefault();create.mutate({data:{name,type,status:'active'}},{onSuccess:()=>{qc.invalidateQueries({queryKey:getGetAutoCraftBaysQueryKey()});setOpen(false);setName('');setType('Детейлинг');}})};
  return <><PageTitle kicker="Пространство сервиса" title="Рабочие посты" detail="Загрузка по постам и доступность оборудования." action={<button className="btn btn-primary" onClick={()=>setOpen(!open)} data-testid="button-new-bay"><Plus size={16}/> Добавить пост</button>}/>
    {open&&<Panel className="mb-5 p-5"><form onSubmit={submit} className="flex flex-wrap items-end gap-3"><label className="text-xs font-semibold text-muted-foreground">Название<input className="field mt-1.5" required value={name} onChange={e=>setName(e.target.value)} data-testid="input-bay-name"/></label><label className="text-xs font-semibold text-muted-foreground">Тип поста<input className="field mt-1.5" required value={type} onChange={e=>setType(e.target.value)} data-testid="input-bay-type"/></label><button className="btn btn-primary" disabled={create.isPending} data-testid="button-save-bay">{create.isPending?'Добавляем…':'Добавить пост'}</button></form>{create.isError&&<p className="mt-2 text-sm text-destructive">Пост не создан.</p>}</Panel>}
    {list.isLoading?<Panel><LoadingRows/></Panel>:list.isError?<ErrorState retry={()=>list.refetch()}/>:list.data?.length?<div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{list.data.map((b,i)=><Panel className="overflow-hidden" key={b.id} data-testid={`card-bay-${b.id}`}><div className={`h-1 ${b.status==='active'?'bg-primary':'bg-muted-foreground/35'}`}/><div className="p-5"><div className="flex items-start justify-between"><div><div className="eyebrow">Пост {String(i+1).padStart(2,'0')}</div><h2 className="display mt-1 text-xl font-semibold">{b.name}</h2><div className="mt-1 text-xs text-muted-foreground">{b.type}</div></div><Status warm={b.status==='active'}>{b.status==='active'?'Активен':'На обслуживании'}</Status></div><div className="mt-5 rounded-xl bg-muted/55 p-4">{b.currentOrderId?<><div className="text-xs text-muted-foreground">Автомобиль на посту</div><Link href={`/orders/${b.currentOrderId}`} className="mt-1 inline-flex items-center gap-2 text-sm font-semibold text-primary" data-testid={`link-bay-order-${b.id}`}>{b.currentOrderNumber||`Заказ ${b.currentOrderId}`} <ArrowRight size={14}/></Link></>:<div className="flex items-center gap-2 text-sm text-muted-foreground"><CheckCircle2 size={16}/> Свободен</div>}</div><div className="mt-4 flex justify-end"><button className="btn btn-quiet !min-h-9 !px-3 text-xs" onClick={()=>update.mutate({bayId:b.id,data:{status:b.status==='active'?'maintenance':'active'}},{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftBaysQueryKey()})})} data-testid={`button-toggle-bay-${b.id}`}>{b.status==='active'?'На обслуживание':'Вернуть в работу'}</button></div></div></Panel>)}</div>:<Panel><EmptyState title="Постов нет" text="Создайте пост, чтобы назначать его новым заказам." action={<button className="btn btn-primary" onClick={()=>setOpen(true)} data-testid="button-empty-bay">Создать пост</button>}/></Panel>}
  </>;
}

const bookingSchema=z.object({name:z.string().min(2,'Укажите имя'),phone:z.string().min(7,'Проверьте номер телефона'),vehicleMake:z.string().min(1,'Укажите марку'),vehicleModel:z.string().min(1,'Укажите модель'),vehicleClass:z.enum(['compact','sedan','crossover','suv','premium']),serviceId:z.string(),desiredAt:z.string().min(1,'Выберите время'),comment:z.string()});
type BookingValues=z.infer<typeof bookingSchema>;
function Public() {
  const qc=useQueryClient();
  const landing=useGetAutoCraftPublicLanding(); const create=useCreateAutoCraftAppointment({mutation:{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftAppointmentsQueryKey()})}});
  const defaults:BookingValues={name:'',phone:'',vehicleMake:'',vehicleModel:'',vehicleClass:'sedan',serviceId:'',desiredAt:'',comment:''};
  const form=useForm<BookingValues>({resolver:zodResolver(bookingSchema),defaultValues:defaults});
  const [receipt,setReceipt]=useState('');
  const cls=form.watch('vehicleClass'); const serviceId=form.watch('serviceId');
  const estimate=useMemo(()=>{const svc=landing.data?.services.find(s=>String(s.id)===serviceId);return svc?Math.round(svc.basePrice*(svc.classAdjustments[cls]??1)):0;},[landing.data,serviceId,cls]);
  if(landing.isLoading)return <div className="min-h-[100dvh] bg-[#202323] p-5"><div className="skeleton mx-auto mt-24 h-96 max-w-5xl"/></div>;
  if(landing.isError||!landing.data)return <div className="min-h-[100dvh] bg-[#202323] p-6 text-center text-white"><h1 className="mt-28 text-2xl">Сайт сервиса временно недоступен</h1><button className="btn btn-primary mt-5" onClick={()=>landing.refetch()} data-testid="button-public-retry">Повторить</button></div>;
  const site=landing.data;
  const phoneDigits=site.phone.replace(/\D/g,'');
  const phoneHref=`${site.phone.trim().startsWith('+')?'+':''}${phoneDigits}`;
  return <div className="min-h-[100dvh] bg-[#202323] text-[#f4f0e8]">
    <header className="sticky top-0 z-30 border-b border-white/10 bg-[#202323]/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1240px] flex-wrap items-center justify-between gap-x-4 gap-y-3 px-4 py-3 sm:px-5">
        <Link href="/" className="display flex items-center gap-2 text-lg font-bold" data-testid="public-brand"><span className="grid h-8 w-8 place-items-center rounded-lg bg-[#aa704b] text-[#202323]"><Wrench size={16}/></span>AutoCraft <span className="-ml-2 text-[#d09b75]">55</span></Link>
        <div className="order-2 flex flex-1 justify-end gap-2 sm:order-3 sm:flex-none">
          <Link href="/login" className="btn !min-h-10 !px-3 text-[10px] sm:text-xs" aria-label="Демо CRM — вход для сотрудников" data-testid="button-public-demo-login">
            <Users size={14}/><span className="hidden sm:inline">Демо CRM · вход для сотрудников</span><span className="sm:hidden">Демо CRM</span>
          </Link>
          <Link href={`/track/${DEMO_TRACKER_TOKEN}`} className="btn border border-white/20 !min-h-10 !px-3 text-[10px] text-white sm:text-xs" aria-label="Пример трекера автомобиля для клиента" data-testid="button-public-demo-tracker">
            <CarFront size={14}/><span className="hidden md:inline">Пример трекера авто для клиента</span><span className="md:hidden">Трекер</span>
          </Link>
        </div>
        <nav className="order-3 hidden items-center gap-7 text-xs text-white/60 lg:flex"><a href="#services">Услуги</a><a href="#approach">Подход</a><a href="#booking">Запись</a></nav>
        {phoneDigits.length>=7&&<a href={`tel:${phoneHref}`} className="hidden text-xs font-semibold text-[#dfb391] xl:block" data-testid="link-public-phone">{site.phone}</a>}
      </div>
    </header>
    <main>
      <section className="relative mx-auto grid min-h-[620px] max-w-[1240px] items-center gap-8 overflow-hidden px-5 py-12 lg:grid-cols-[.95fr_1.05fr] lg:py-16"><div className="absolute inset-y-0 right-0 hidden w-[64%] lg:block"><img src={appAsset('images/autocraft-hero.jpg')} alt="Автомобиль в студии AutoCraft 55" className="h-full w-full object-cover opacity-80" fetchPriority="high"/><div className="absolute inset-0 bg-gradient-to-r from-[#202323] via-[#202323]/65 to-transparent"/></div><div className="relative z-10 max-w-xl"><div className="mb-6 inline-flex items-center gap-2 border border-[#d09b75]/35 px-3 py-2 text-[10px] uppercase tracking-[.18em] text-[#d09b75]"><span className="h-1.5 w-1.5 rounded-full bg-[#d09b75]"/> Студия ухода за автомобилем · Омск</div><h1 className="display text-5xl font-semibold leading-[.98] tracking-[-.045em] sm:text-6xl">Блеск, который<br/><span className="text-[#d09b75]">держит дистанцию.</span></h1><p className="mt-6 max-w-md text-base leading-7 text-white/60">Деликатный уход, защита кузова и сервис с точным пониманием каждой детали.</p><div className="mt-8 flex flex-wrap gap-3"><a href="#booking" className="btn bg-[#bd835c] text-[#202323]" data-testid="button-hero-booking">Записаться на сервис <ArrowRight size={16}/></a><a href="#services" className="btn border border-white/20 text-white" data-testid="button-hero-services">Посмотреть услуги</a></div><div className="mt-12 flex gap-8 border-t border-white/15 pt-5"><div><div className="display text-xl font-semibold">Демо</div><div className="mt-1 text-[10px] uppercase tracking-wider text-white/45">примерный прайс</div></div><div><div className="display text-xl font-semibold">Каждый этап</div><div className="mt-1 text-[10px] uppercase tracking-wider text-white/45">прозрачен клиенту</div></div></div></div><div className="relative z-10 lg:hidden"><img src={appAsset('images/autocraft-hero.jpg')} alt="Детейлинг-студия AutoCraft 55" className="h-[320px] w-full rounded-xl object-cover" fetchPriority="high"/></div><div className="absolute bottom-8 right-5 hidden text-right text-[10px] uppercase tracking-[.2em] text-white/40 lg:block">Точная работа<br/>в правильном свете</div></section>
      <section id="services" className="bg-[#e9e5dc] py-16 text-[#292c2a]"><div className="mx-auto max-w-[1240px] px-5"><div className="flex flex-wrap items-end justify-between gap-4"><div><div className="eyebrow !text-[#9b603b]">Сервис без догадок</div><h2 className="display mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">Уход по делу</h2></div><p className="max-w-sm text-sm leading-6 text-[#6e716d]">В каталоге указаны демонстрационные цены. Уточните и замените их перед запуском.</p></div>{site.services.length?<div className="mt-8 grid gap-3 md:grid-cols-2">{site.services.map((s,i)=><article key={s.id} className="flex flex-wrap items-center justify-between gap-4 border border-[#d2cec4] bg-[#f2efe8] p-5" data-testid={`public-service-${s.id}`}><div className="flex items-start gap-4"><span className="display text-xs text-[#a26843]">0{i+1}</span><div><div className="eyebrow !text-[#888981]">{categoryNames[s.category]}</div><h3 className="mt-1 font-semibold">{s.name}</h3><p className="mt-1 max-w-md text-xs leading-5 text-[#777970]">{s.description}</p></div></div><div className="text-right"><div className="display text-lg font-semibold">{rub(s.basePrice)}</div><div className="text-[10px] text-[#777970]">от · {s.durationMinutes} мин</div></div></article>)}</div>:<div className="mt-8 rounded-xl border border-dashed border-[#bdb9af] p-10 text-center text-sm text-[#777970]">Прайс-лист сейчас обновляется. Позвоните нам, чтобы узнать стоимость.</div>}</div></section>
      <section id="approach" className="mx-auto grid max-w-[1240px] gap-8 px-5 py-16 lg:grid-cols-[.8fr_1.2fr] lg:py-24"><div><div className="eyebrow text-[#d09b75]">Наш подход</div><h2 className="display mt-3 text-3xl font-semibold leading-tight sm:text-4xl">Видим то, что<br/>скрыто в бликах.</h2><p className="mt-4 max-w-md text-sm leading-6 text-white/55">Чистая подготовка, честная смета и фото каждого важного этапа. Работаем аккуратно — результат говорит за нас.</p><div className="mt-8 space-y-4">{[['01','Осмотр без спешки'],['02','Смета до начала работ'],['03','Фотоотчёт в личном трекере']].map(([n,t])=><div key={n} className="flex items-center gap-4 border-t border-white/10 pt-4"><span className="display text-xs text-[#d09b75]">{n}</span><span className="text-sm">{t}</span><Check size={15} className="ml-auto text-[#d09b75]"/></div>)}</div></div><div className="grid gap-3 sm:grid-cols-2"><figure className="relative min-h-[250px] overflow-hidden sm:col-span-2"><img src={appAsset('images/detailing-process.jpg')} alt="Мастер устанавливает защитную плёнку" className="absolute inset-0 h-full w-full object-cover" loading="lazy" decoding="async"/><figcaption className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/75 to-transparent px-5 pb-4 pt-14 text-sm">Точная установка защитной плёнки</figcaption></figure><figure className="relative min-h-[210px] overflow-hidden"><img src={appAsset('images/detailing-finish.jpg')} alt="Автомобиль после профессионального ухода" className="absolute inset-0 h-full w-full object-cover" loading="lazy" decoding="async"/><figcaption className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/75 to-transparent px-4 pb-3 pt-12 text-xs">Финишный контроль</figcaption></figure><div className="flex min-h-[210px] flex-col justify-between bg-[#2d3331] p-5"><Sparkles size={19} className="text-[#d09b75]"/><div><div className="display text-xl font-semibold">Свет — наш инструмент.</div><p className="mt-2 text-xs leading-5 text-white/50">Показываем результат честно, без фильтров и обещаний на словах.</p></div></div></div></section>
      <section id="booking" className="bg-[#302f2b] py-16"><div className="mx-auto grid max-w-[1240px] gap-10 px-5 lg:grid-cols-[.75fr_1.25fr]"><div><div className="eyebrow text-[#d09b75]">Ваш следующий шаг</div><h2 className="display mt-3 text-3xl font-semibold sm:text-4xl">Запишитесь<br/>на удобное время.</h2><p className="mt-4 max-w-sm text-sm leading-6 text-white/55">Оставьте контакты и автомобиль — администратор подтвердит визит и уточнит детали.</p><div className="mt-8 space-y-3 text-sm text-white/70"><div className="flex gap-3"><MapPin size={16} className="text-[#d09b75]"/>{site.address}</div><div className="flex gap-3"><Clock3 size={16} className="text-[#d09b75]"/>{site.hours}</div><div className="flex gap-3"><Phone size={16} className="text-[#d09b75]"/>{site.phone}</div></div></div><div className="border border-white/10 bg-[#252725] p-5 sm:p-7">{receipt?<div className="flex min-h-[360px] flex-col items-center justify-center text-center"><div className="mb-4 grid h-14 w-14 place-items-center rounded-full bg-[#45554c] text-[#b1d0b8]"><CheckCircle2 size={25}/></div><h3 className="display text-2xl font-semibold">Заявка отправлена</h3><p className="mt-2 max-w-sm text-sm text-white/60">{receipt}</p><button className="btn btn-primary mt-6" onClick={()=>{setReceipt('');form.reset(defaults);}} data-testid="button-booking-another">Новая запись</button></div>:<Form {...form}><form onSubmit={form.handleSubmit(values=>create.mutate({data:{...values,serviceId:values.serviceId?Number(values.serviceId):null,desiredAt:new Date(values.desiredAt).toISOString()}},{onSuccess:r=>setReceipt(r.message),onError:()=>{}}))} className="grid gap-4 sm:grid-cols-2">
          {([{name:'name',label:'Ваше имя',placeholder:'Имя и фамилия'},{name:'phone',label:'Телефон',placeholder:'+7 (___) ___-__-__'},{name:'vehicleMake',label:'Марка',placeholder:'Например, Toyota'},{name:'vehicleModel',label:'Модель',placeholder:'Например, Camry'}] as const).map(item=><FormField key={item.name} control={form.control} name={item.name} render={({field})=><FormItem><FormLabel className="text-xs text-white/65">{item.label}</FormLabel><FormControl><Input className="field !border-white/15 !bg-[#303331] !text-white" placeholder={item.placeholder} {...field} data-testid={`input-booking-${item.name}`}/></FormControl><FormMessage/></FormItem>}/>)}
          <FormField control={form.control} name="vehicleClass" render={({field})=><FormItem><FormLabel className="text-xs text-white/65">Класс автомобиля</FormLabel><FormControl><select className="field !border-white/15 !bg-[#303331] !text-white" {...field} data-testid="select-booking-class">{site.vehicleClasses.map(c=><option key={c.value} value={c.value}>{c.label}</option>)}</select></FormControl><FormMessage/></FormItem>}/>
          <FormField control={form.control} name="serviceId" render={({field})=><FormItem><FormLabel className="text-xs text-white/65">Услуга</FormLabel><FormControl><select className="field !border-white/15 !bg-[#303331] !text-white" {...field} data-testid="select-booking-service"><option value="">Помогите выбрать</option>{site.services.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></FormControl><FormMessage/></FormItem>}/>
          <FormField control={form.control} name="desiredAt" render={({field})=><FormItem><FormLabel className="text-xs text-white/65">Желаемые дата и время</FormLabel><FormControl><Input type="datetime-local" className="field !border-white/15 !bg-[#303331] !text-white" {...field} data-testid="input-booking-date"/></FormControl><FormMessage/></FormItem>}/>
          <FormField control={form.control} name="comment" render={({field})=><FormItem className="sm:col-span-2"><FormLabel className="text-xs text-white/65">Комментарий</FormLabel><FormControl><textarea className="field !border-white/15 !bg-[#303331] !text-white" rows={3} placeholder="Что важно учесть?" {...field} data-testid="input-booking-comment"/></FormControl><FormMessage/></FormItem>}/>
          {serviceId&&<div className="sm:col-span-2 flex justify-between rounded-lg bg-white/[.05] px-4 py-3 text-sm"><span className="text-white/55">Ориентировочная стоимость для класса «{classNames[cls]}»</span><strong>{rub(estimate)}</strong></div>}
          {create.isError&&<div role="alert" className="sm:col-span-2 text-sm text-[#f2a399]">Заявка не отправлена. Проверьте данные и попробуйте ещё раз.</div>}
          <Button type="submit" disabled={create.isPending} className="btn bg-[#bd835c] text-[#202323] sm:col-span-2" data-testid="button-submit-booking">{create.isPending?'Отправляем…':'Отправить заявку'} <ArrowRight size={15}/></Button>
          <div className="sm:col-span-2 text-[10px] leading-4 text-white/35">Нажимая кнопку, вы соглашаетесь на обработку контактных данных для подтверждения записи.</div>
        </form></Form>}</div></div></section>
    </main><footer className="mx-auto flex max-w-[1240px] flex-wrap items-center justify-between gap-3 px-5 py-6 text-xs text-white/40"><span>© AutoCraft 55 · {site.city}</span><Link href="/login" className="hover:text-white/70" data-testid="link-staff-login">Вход для сотрудников</Link><span>{site.address}</span></footer>
  </div>;
}

function TrackedPhoto({token,id}:{token:string;id:number}) {
  const photo=useGetAutoCraftPublicTrackedPhoto(token,id,{query:{queryKey:getGetAutoCraftPublicTrackedPhotoQueryKey(token,id)}});
  const [url,setUrl]=useState('');
  useEffect(()=>{if(!photo.data)return;const next=URL.createObjectURL(photo.data);setUrl(next);return()=>URL.revokeObjectURL(next);},[photo.data]);
  return url?<img src={url} alt="Фото автомобиля на этапе обслуживания" className="h-40 w-full rounded-lg object-cover" loading="lazy" decoding="async" width={400} height={160} data-testid={`tracked-photo-${id}`}/>:<div className="skeleton h-40 rounded-lg" aria-label="Загрузка фотографии"/>;
}
function Tracking() {
  const p=useParams<{token:string}>(); const token=p.token||'';
  const tracking=useGetAutoCraftPublicTracking(token,{query:{queryKey:getGetAutoCraftPublicTrackingQueryKey(token),enabled:!!token}});
  const approve=useApproveAutoCraftExtraWork(); const qc=useQueryClient();
  const t=tracking.data;
  if(tracking.isLoading)return <div className="min-h-[100dvh] bg-[#202323] p-6"><div className="skeleton mx-auto mt-20 h-[450px] max-w-2xl"/></div>;
  if(tracking.isError||!t)return <div className="min-h-[100dvh] bg-[#202323] px-5 py-24 text-center text-white"><CircleHelp className="mx-auto text-[#d09b75]"/><h1 className="display mt-4 text-2xl">Ссылка недоступна</h1><p className="mt-2 text-sm text-white/55">Проверьте адрес или свяжитесь с AutoCraft 55.</p><Link href="/public" className="btn btn-primary mt-6" data-testid="link-tracker-to-public">На сайт сервиса</Link></div>;
  const photos=t.photos;
  return <div className="min-h-[100dvh] bg-[#202323] px-4 py-8 text-[#f4f0e8] sm:px-6"><div className="mx-auto max-w-3xl"><Link href="/public" className="display text-lg font-bold">AutoCraft <span className="text-[#d09b75]">55</span></Link><div className="mt-8 overflow-hidden rounded-2xl border border-white/10 bg-[#292c2a]"><div className="relative p-6 sm:p-8"><div className="eyebrow text-[#d09b75]">Личный прогресс автомобиля</div><h1 className="display mt-2 text-3xl font-semibold">{t.customerFirstName}, ваш автомобиль в работе</h1><p className="mt-2 text-sm text-white/55">{t.vehicle} · заказ {t.orderNumber}</p><div className="mt-6 flex flex-wrap items-center gap-3"><span className="rounded-full bg-[#4a4e49] px-3 py-1.5 text-xs font-semibold text-[#e8c0a0]">{t.statusLabel}</span><span className="text-xs text-white/45">Обновлено {dateText(t.updatedAt)}</span></div><div className="mt-7 flex items-center gap-1">{orderStatuses.slice(0,5).map((s,i)=>{const current=orderStatuses.indexOf(t.status);return <div key={s} className="flex flex-1 flex-col items-center gap-2"><span className={`h-2 w-2 rounded-full ${i<=current?'bg-[#d09b75]':'bg-white/20'}`}/><span className="hidden text-center text-[9px] text-white/45 sm:block">{statusNames[s]}</span></div>})}</div><div className="mt-2 h-px bg-white/10"/><div className="mt-4 text-xs text-white/50">Плановая готовность: <span className="text-white/85">{t.estimatedReadyAt?dateText(t.estimatedReadyAt):'уточняется'}</span></div></div>
      <div className="border-t border-white/10 p-6 sm:p-8"><div className="flex items-center justify-between"><div><div className="eyebrow text-[#d09b75]">Расчёт стоимости</div><h2 className="mt-1 font-semibold">Работы по заказу</h2></div><div className="text-right"><div className="text-[10px] text-white/45">Итого</div><div className="display text-xl font-semibold">{rub(t.total)}</div></div></div><div className="mt-4 divide-y divide-white/10">{t.items.map(item=><div key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-4" data-testid={`public-estimate-${item.id}`}><div><div className="text-sm font-medium">{item.name}</div><div className="mt-1 text-xs text-white/45">{item.quantity} × {rub(item.unitPrice)}</div>{item.approvalStatus==='pending'&&<div className="mt-1 text-[10px] text-[#e7ad81]">Дополнительная работа — требуется ваше согласие</div>}</div><div className="flex items-center gap-3"><strong className="text-sm">{rub(item.subtotal)}</strong>{item.approvalStatus==='pending'&&<div className="flex gap-2"><button className="btn !min-h-8 !bg-[#bd835c] !px-2.5 !text-xs !text-[#202323]" onClick={()=>approve.mutate({token,itemId:item.id,data:{approved:true}},{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftPublicTrackingQueryKey(token)})})} data-testid={`button-approve-extra-${item.id}`}><Check size={13}/> Одобрить</button><button className="btn !min-h-8 !border !border-white/20 !px-2.5 !text-xs !text-white" onClick={()=>approve.mutate({token,itemId:item.id,data:{approved:false}},{onSuccess:()=>qc.invalidateQueries({queryKey:getGetAutoCraftPublicTrackingQueryKey(token)})})} data-testid={`button-decline-extra-${item.id}`}><X size={13}/> Отклонить</button></div>}</div></div>)}</div>{approve.isError&&<p className="mt-3 text-sm text-[#f2a399]">Ответ не отправлен. Попробуйте ещё раз.</p>}</div>
      <div className="border-t border-white/10 p-6 sm:p-8"><div className="eyebrow text-[#d09b75]">Фотоотчёт</div><h2 className="mt-1 font-semibold">Как идёт работа</h2>{photos.length?<div className="mt-4 grid gap-3 sm:grid-cols-2">{photos.map(photo=><div key={photo.id}><TrackedPhoto token={token} id={photo.id}/><div className="mt-2 text-xs text-white/55">{({before:'До работ',process:'Процесс',after:'Готовый результат',damage:'Осмотр'} as Record<string,string>)[photo.category]}</div></div>)}</div>:<p className="mt-4 rounded-lg bg-white/[.04] p-4 text-sm text-white/50">Фото появятся здесь по мере выполнения заказа.</p>}</div></div><div className="mt-4 text-center text-xs text-white/35">AutoCraft 55 · Омск · Только для вас</div></div></div>;
}

function MainApp() {
  const session=useGetAutoCraftSession();
  const [,setLocation]=useLocation();
  const logout=useLogoutAutoCraft();
  const doLogout=()=>logout.mutate(undefined,{onSuccess:()=>{queryClient.clear();setLocation('/login');}});
  const [path]=useLocation();
  const user=session.data?.user;
  const detailerLocked=user?.role==='detailer'&&['/appointments','/clients','/reminders','/services','/team','/bays'].some(p=>path===p||path.startsWith(`${p}/`));
  const advisorLocked=user?.role==='advisor'&&['/services','/team','/bays'].some(p=>path===p||path.startsWith(`${p}/`));
  const roleLocked=detailerLocked||advisorLocked;
  useEffect(()=>{if(roleLocked)setLocation(user?.role==='detailer'?'/orders':'/');},[roleLocked,setLocation,user?.role]);
  if(path==='/'||path==='/public')return <Public/>;
  if(path.startsWith('/track/'))return <Tracking/>;
  if(path==='/login')return <Login/>;
  if(session.isLoading)return <div className="min-h-[100dvh] bg-background p-8"><div className="skeleton mx-auto mt-24 h-[420px] max-w-4xl"/></div>;
  if(!session.data?.authenticated||!session.data.user)return <Login/>;
  const authenticatedUser=session.data.user;
  const role=authenticatedUser.role;
  if(roleLocked)return null;
  return <Shell user={authenticatedUser} logout={doLogout}><Switch>
    <Route path="/dashboard" component={()=> <Dashboard role={role} userId={authenticatedUser.id}/>}/>
    <Route path="/orders" component={Orders}/>
    <Route path="/orders/:id" component={OrderDetail}/>
    <Route path="/appointments" component={Appointments}/>
    <Route path="/clients" component={Clients}/>
    <Route path="/clients/:id" component={ClientDetail}/>
    <Route path="/reminders" component={Reminders}/>
    <Route path="/services" component={Services}/>
    <Route path="/team" component={Team}/>
    <Route path="/bays" component={Bays}/>
    <Route component={NotFound}/>
  </Switch></Shell>;
}
function Router() {
  const [location]=useLocation();
  return <ErrorBoundary resetKey={location}><MainApp/></ErrorBoundary>;
}
function App() {
  return <QueryClientProvider client={queryClient}><TooltipProvider><WouterRouter base={import.meta.env.BASE_URL.replace(/\/$/,'')}><Router/></WouterRouter><Toaster/></TooltipProvider></QueryClientProvider>;
}
export default App;
