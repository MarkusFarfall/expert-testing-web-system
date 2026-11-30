"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowDownToLine, ArrowRight, CalendarDays, ChartNoAxesCombined, ChevronLeft, ChevronRight, FileSpreadsheet, FileText, Search, SlidersHorizontal } from "lucide-react";
import { CountUp, EmptyState, ErrorBox, Loading, PageHeading, useApi } from "@/components/ui";
import { formatDate, modeLabels, type ExamData, type ResultRow } from "@/lib/types";

export function Statistics({ admin = false }: { admin?: boolean }) {
  const [name, setName] = useState(""), [from, setFrom] = useState(""), [to, setTo] = useState(""), [exam, setExam] = useState("");
  const [query, setQuery] = useState(""), [page, setPage] = useState(1);
  const { data: examList } = useApi<ExamData[]>(admin ? "admin/exams" : "exams");
  const [busyExport, setBusyExport] = useState(false);
  async function runExport(format: "xlsx" | "pdf") {
    if (!data) return;
    setBusyExport(true);
    try { const { exportStatistics } = await import("@/lib/files"); await exportStatistics(data, format, query); }
    catch (e) { window.alert((e as Error).message); }
    finally { setBusyExport(false); }
  }
  const { data, error, refresh, pending } = useApi<ResultRow[]>(`${admin ? "admin/stats" : "results"}?${query}`, { keepPrevious: true });
  // Фильтры применяются сразу: выпадающие списки и даты — по выбору, поиск по ФИО — после короткой паузы.
  function apply(next: Partial<{ name: string; exam: string; from: string; to: string }> = {}) {
    const values = { name, exam, from, to, ...next };
    const params = new URLSearchParams();
    if (values.name.trim()) params.set("name", values.name.trim());
    if (values.exam) params.set("exam", values.exam);
    if (values.from) params.set("from", values.from);
    if (values.to) params.set("to", values.to);
    setQuery(params.toString()); setPage(1);
  }
  const firstName = useRef(true);
  useEffect(() => {
    if (firstName.current) { firstName.current = false; return; }
    const timer = setTimeout(() => apply(), 350);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [name]);
  function filter(event: FormEvent) { event.preventDefault(); apply(); }
  const pages = Math.max(1, Math.ceil((data?.length ?? 0) / 10));
  const current = Math.min(page, pages);
  const average = data?.length ? Math.round(data.reduce((sum, r) => sum + r.percentage, 0) / data.length) : 0;
  return <div className="statistics-view">
    <form className="filter-bar stats-filter" onSubmit={filter}><div className="input-with-icon"><Search size={17}/><input className="filter-input" aria-label="Поиск по ФИО" placeholder="Поиск по ФИО" value={name} onChange={(e) => setName(e.target.value)}/></div><select aria-label="Фильтр по тесту" value={exam} onChange={(e) => { setExam(e.target.value); apply({ exam: e.target.value }); }}><option value="">Все тесты</option>{(examList ?? []).map((x) => <option value={x.id} key={x.id}>{x.name}</option>)}</select><div className="date-filter"><CalendarDays size={15}/><input type="date" aria-label="Дата начала периода" value={from} onChange={(e) => { setFrom(e.target.value); apply({ from: e.target.value }); }} max={to || undefined}/><span>—</span><input type="date" aria-label="Дата окончания периода" value={to} onChange={(e) => { setTo(e.target.value); apply({ to: e.target.value }); }} min={from || undefined}/></div><button className="button secondary" type="submit"><SlidersHorizontal size={14}/>Применить</button></form>
    <ErrorBox message={error} onRetry={refresh}/>{!data && !error ? <Loading/> : data && <>
      {pending && <div className="updating-bar" role="status" aria-label="Обновляем результаты"/>}<div className="admin-metrics"><div className="admin-metric"><span>Завершено тестов</span><strong><CountUp value={data.length} duration={600}/></strong><small>{query ? "С учётом выбранных фильтров" : admin ? "За всё время работы платформы" : "В текущем браузере"}</small></div><div className="admin-metric"><span>Средний результат</span><strong><CountUp value={average} duration={600}/>%</strong><small>Доля правильных ответов</small></div><div className="admin-metric"><span>Правильных ответов</span><strong><CountUp value={data.reduce((sum, r) => sum + r.correctCount, 0)} duration={600}/></strong><small>Из {data.reduce((sum, r) => sum + r.total, 0)} вопросов во всех тестах</small></div></div>
      <div className="data-toolbar"><h2>{admin ? "Все прохождения" : "История тестирования"} <span className="count-pill">{data.length}</span></h2>{admin && <div><button type="button" className="button small" disabled={busyExport} onClick={() => runExport("xlsx")}><FileSpreadsheet size={15}/>Excel<ArrowDownToLine size={13}/></button><button type="button" className="button small" disabled={busyExport} onClick={() => runExport("pdf")}><FileText size={15}/>PDF<ArrowDownToLine size={13}/></button></div>}</div>
      {!data.length ? <EmptyState icon={<ChartNoAxesCombined size={32}/>} title={query ? "Ничего не найдено" : "Здесь будут ваши результаты"} text={query ? "За выбранный период нет завершённых тестов с таким ФИО. Попробуйте изменить фильтры." : admin ? "Завершённые прохождения появятся в общей статистике автоматически." : "Пройдите первый тест — мы сохраним результат и подробный разбор ошибок в вашей истории."} action={!query ? { href: "/testing", label: "Пройти тестирование" } : undefined}/> : <><div className="table-wrap"><table><thead><tr><th>Эксперт</th><th>Тест</th><th>Дата и время</th><th>Режим</th><th>Верно / неверно</th><th>Результат</th><th><span className="sr-only">Действия</span></th></tr></thead><tbody>{data.slice((current - 1) * 10, current * 10).map((r) => <tr key={r.id}><td><span className="table-name">{r.fullName}</span><span className="table-secondary">{r.total} вопросов</span></td><td>{r.examName ?? "—"}</td><td style={{ whiteSpace: "nowrap" }}>{formatDate(r.finishedAt || r.startedAt, true)}</td><td><span className="badge">{modeLabels[r.mode]}</span></td><td><span style={{ color: "#6b9c84" }}>{r.correctCount}</span> <span style={{ color: "#c2cbd8" }}>/</span> <span style={{ color: "#bd8980" }}>{r.total - r.correctCount}</span></td><td><span className={`score-chip ${r.percentage >= 80 ? "good" : r.percentage < 50 ? "low" : ""}`}>{r.percentage}%</span></td><td><Link className="table-link" href={`/results/view?id=${r.id}`} aria-label={`Посмотреть результат: ${r.fullName}`}><ArrowRight size={16}/></Link></td></tr>)}</tbody></table></div><div className="pagination"><span>Показано {(current - 1) * 10 + 1}–{Math.min(current * 10, data.length)} из {data.length}</span><div><button className="button small" onClick={() => setPage(current - 1)} disabled={current === 1} aria-label="Предыдущая страница"><ChevronLeft size={14}/></button><span className="flex items-center px-2">{current} / {pages}</span><button className="button small" onClick={() => setPage(current + 1)} disabled={current === pages} aria-label="Следующая страница"><ChevronRight size={14}/></button></div></div></>}
    </>}
  </div>;
}
export function ResultsPage() {
  return <><PageHeading eyebrow="ЛИЧНЫЙ ПРОГРЕСС" title="Мои результаты" description="Ваши завершённые тесты и работа над ошибками. История доступна в этом браузере." action={<Link href="/testing" className="button primary">Новый тест<ArrowRight size={15}/></Link>}/><Statistics/></>;
}
