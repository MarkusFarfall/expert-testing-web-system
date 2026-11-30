"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { ArrowUpRight, BookOpen, ChartNoAxesCombined, Check, ChevronRight, CircleHelp, Eye, FileText, GraduationCap, House, LayoutDashboard, LockKeyhole, Menu, PanelLeftClose, PanelLeftOpen, ShieldCheck, X } from "lucide-react";
import { Emblem } from "@/components/brand";

const DRAWER_QUERY = "(max-width: 1099px)";
const isMobile = () => window.matchMedia(DRAWER_QUERY).matches;
const subscribeMobile = (callback: () => void) => {
  const query = window.matchMedia(DRAWER_QUERY);
  query.addEventListener("change", callback);
  return () => query.removeEventListener("change", callback);
};
const BIG_TEXT_KEY = "ktpp_big_text";
// Крупный шрифт — переключатель из браузерного хранилища; выбор запоминается между визитами.
let memoryBigText = false;
const bigTextListeners = new Set<() => void>();
const readBigText = () => { try { return localStorage.getItem(BIG_TEXT_KEY) === "1"; } catch { return memoryBigText; } };
const subscribeBigText = (callback: () => void) => {
  bigTextListeners.add(callback);
  window.addEventListener("storage", callback);
  return () => { bigTextListeners.delete(callback); window.removeEventListener("storage", callback); };
};
function writeBigText(value: boolean) {
  memoryBigText = value;
  try { localStorage.setItem(BIG_TEXT_KEY, value ? "1" : "0"); } catch { /* режим только на сессию */ }
  bigTextListeners.forEach((callback) => callback());
}
const SIDEBAR_COLLAPSED_KEY = "ktpp_sidebar_collapsed";
// Сервер всегда рендерит полную панель; настройка читается после гидратации.
// Память остаётся источником истины, даже если браузер запрещает запись в storage.
let memorySidebarCollapsed: boolean | undefined;
const sidebarListeners = new Set<() => void>();
const readSidebarCollapsed = () => {
  if (memorySidebarCollapsed !== undefined) return memorySidebarCollapsed;
  try { return localStorage.getItem(SIDEBAR_COLLAPSED_KEY) === "1"; } catch { return false; }
};
const subscribeSidebarCollapsed = (callback: () => void) => {
  const onStorage = (event: StorageEvent) => {
    if (event.key !== SIDEBAR_COLLAPSED_KEY && event.key !== null) return;
    memorySidebarCollapsed = undefined;
    callback();
  };
  sidebarListeners.add(callback);
  window.addEventListener("storage", onStorage);
  return () => { sidebarListeners.delete(callback); window.removeEventListener("storage", onStorage); };
};
function writeSidebarCollapsed(value: boolean) {
  memorySidebarCollapsed = value;
  try { localStorage.setItem(SIDEBAR_COLLAPSED_KEY, value ? "1" : "0"); } catch { /* режим только на сессию */ }
  sidebarListeners.forEach((callback) => callback());
}
const mainNav = [
  { href: "/", title: "Обзор платформы", icon: LayoutDashboard },
  { href: "/testing", title: "Пройти тестирование", icon: GraduationCap },
  { href: "/questions", title: "Банк вопросов", icon: BookOpen },
  { href: "/results", title: "Мои результаты", icon: ChartNoAxesCombined },
];
const infoNav = [
  { href: "/documents", title: "Реестр документов", icon: FileText },
  { href: "/help", title: "Помощь и поддержка", icon: CircleHelp },
];
export function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname().replace(/\/+$/, "") || "/";
  const [openPath, setOpenPath] = useState<string | null>(null);
  const accessible = useSyncExternalStore(subscribeBigText, readBigText, () => false);
  const setAccessible = writeBigText;
  const collapsed = useSyncExternalStore(subscribeSidebarCollapsed, readSidebarCollapsed, () => false);
  useEffect(() => { document.documentElement.classList.toggle("big-text", accessible); }, [accessible]);
  const open = openPath === pathname;
  const setOpen = (value: boolean) => setOpenPath(value ? pathname : null);
  const mobile = useSyncExternalStore(subscribeMobile, isMobile, () => false);
  const compact = collapsed && !mobile;
  const sidebarToggleLabel = collapsed ? "Развернуть боковую панель" : "Свернуть боковую панель";
  const sidebarRef = useRef<HTMLElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open || !mobile) return;
    const sidebar = sidebarRef.current;
    const previous = document.activeElement as HTMLElement | null;
    const oldOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const focusable = () => Array.from(sidebar?.querySelectorAll<HTMLElement>('a[href], button:not([disabled])') ?? []);
    focusable()[0]?.focus();
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape") { setOpenPath(null); menuButtonRef.current?.focus(); }
      if (e.key === "Tab") {
        const items = focusable(); const first = items[0], last = items[items.length - 1];
        if (!first) return;
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", close);
    return () => { document.body.style.overflow = oldOverflow; document.removeEventListener("keydown", close); previous?.focus(); };
  }, [open, mobile]);
  const active = (pathname === "/test" || pathname.startsWith("/test/")) ? "/testing" : pathname.startsWith("/results/") ? "/results" : pathname;
  const title = [...mainNav, ...infoNav, { href: "/admin", title: "Администрирование" }].find((n) => n.href === active)?.title ?? "Тестирование экспертов";
  return <div className={`portal ${collapsed ? "sidebar-collapsed" : ""}`}>
    <a href="#main-content" className="skip-link">Перейти к содержимому</a>
    {mobile && open && <button className="sidebar-overlay" onClick={() => setOpen(false)} aria-label="Закрыть меню"/>}
    <aside id="main-navigation" ref={sidebarRef} inert={mobile && !open} onClick={(event) => { if ((event.target as HTMLElement).closest("a")) setOpen(false); }} className={`sidebar ${open ? "is-open" : ""}`} aria-label="Основная навигация">
      <Link href="/" className="brand" aria-label="КТПП — главная" title={compact ? "КТПП — главная" : undefined}><Emblem className="brand-emblem"/><span className="brand-copy"><strong>КТПП</strong><span className="brand-caption">Союз «Калининградская<br/>торгово-промышленная палата»</span></span></Link>
      <div className="sidebar-body"><div className="sidebar-section-label">Платформа эксперта</div>
        <nav className="nav-list">{mainNav.map((item) => <Link key={item.href} href={item.href} className={`nav-item ${active === item.href ? "active" : ""}`} aria-label={item.title} title={compact ? item.title : undefined} aria-current={active === item.href ? "page" : undefined}><item.icon size={22} strokeWidth={1.7} aria-hidden="true"/><span className="nav-label">{item.title}</span>{active === item.href && <span className="nav-active-dot"/>}</Link>)}</nav>
        <div className="sidebar-section-label info-label">Информация</div>
        <nav className="nav-list">{infoNav.map((item) => <Link key={item.href} href={item.href} className={`nav-item ${active === item.href ? "active" : ""}`} aria-label={item.title} title={compact ? item.title : undefined} aria-current={active === item.href ? "page" : undefined}><item.icon size={22} strokeWidth={1.7} aria-hidden="true"/><span className="nav-label">{item.title}</span></Link>)}</nav>
      </div>
      <div className="sidebar-bottom"><div className="trust-card"><span className="trust-icon"><ShieldCheck size={23} strokeWidth={1.6}/></span><strong>Единый стандарт.<br/>Надёжный результат.</strong><p>Профессиональные знания<br/>для профессиональных решений.</p><span className="trust-divider"/><div><span className="status-dot"/>Данные хранятся на сервере</div></div><Link className={`admin-link ${active === "/admin" ? "active" : ""}`} href="/admin" aria-label="Администратору" title={compact ? "Администратору" : undefined} aria-current={active === "/admin" ? "page" : undefined}><LockKeyhole size={18} aria-hidden="true"/><span className="admin-label">Администратору</span><ArrowUpRight className="admin-external-icon" size={16} aria-hidden="true"/></Link><div className="sidebar-copyright">© {new Date().getFullYear()} Союз «Калининградская ТПП»</div></div>
    </aside>
    <div className="main-area"><header className="topbar"><div className="topbar-left"><button type="button" className="icon-button sidebar-toggle" onClick={() => writeSidebarCollapsed(!collapsed)} aria-controls="main-navigation" aria-expanded={!collapsed} aria-label={sidebarToggleLabel} title={sidebarToggleLabel}>{collapsed ? <PanelLeftOpen size={22} aria-hidden="true"/> : <PanelLeftClose size={22} aria-hidden="true"/>}</button><button ref={menuButtonRef} aria-controls="main-navigation" className="icon-button mobile-menu" onClick={() => setOpen(!open)} aria-label={open ? "Закрыть меню" : "Открыть меню"} aria-expanded={open}>{open ? <X size={26}/> : <Menu size={26}/>}</button><div><span className="topbar-eyebrow">Цифровые сервисы</span><p>Портал профессионального тестирования</p></div></div><div className="topbar-actions"><span className="online-status"><span className="status-dot"/>Онлайн-тестирование</span><span className="topbar-separator"/><button className={`icon-button accessibility-button ${accessible ? "selected" : ""}`} onClick={() => setAccessible(!accessible)} aria-label="Версия с увеличенным шрифтом" aria-pressed={accessible} title="Увеличить шрифт"><Eye size={22}/>{accessible && <Check size={13}/>}</button><Link href="/help" className="icon-button" aria-label="Помощь" title="Помощь"><CircleHelp size={22}/></Link><span className="language-tag">РУС</span></div></header>
      <main tabIndex={-1} id="main-content" className="main-content"><div className="breadcrumbs"><Link href="/" aria-label="Главная"><House size={16}/></Link><ChevronRight size={14}/><span>Цифровые сервисы</span><ChevronRight size={14}/><span className="breadcrumb-current">{pathname === "/" ? "Тестирование экспертов" : title}</span></div><div className="page-enter" key={pathname}>{children}</div></main>
      <footer className="footer"><span>КТПП · Система «Экспертиза»</span><div><span className="footer-location">Калининград, Россия</span><Link href="/documents?document=privacy">Обработка данных</Link><Link href="/admin">Администратору</Link><Link href="/help">Обратная связь<ArrowUpRight size={12}/></Link></div></footer>
    </div>
  </div>;
}
