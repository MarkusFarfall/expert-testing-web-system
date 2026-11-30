// Попытки тестирования: создание, ответы, завершение и список результатов.
import { db } from "../db.ts";
import { attempts, exams } from "../schema.ts";
import { and, desc, eq, gte, ilike, lt } from "../drizzle.ts";
import type { AttemptData, ResultRow } from "../types.ts";
import { PortalError } from "./errors.ts";
import { getQuestionBank } from "./questions.ts";
import { integer, validateName } from "./validation.ts";
export async function createAttempt(input: Record<string, unknown>, visitorId: string) {
  const fullName = validateName(input.fullName);
  if (input.mode !== "general" && input.mode !== "selective") throw new PortalError("Выберите режим тестирования.");
  const examId = integer(input.examId, "Идентификатор теста", 1, 2147483647);
  if (!(await db.select({ id: exams.id }).from(exams).where(eq(exams.id, examId))).length) throw new PortalError("Выбранный тест не найден.", 404);
  const all = await getQuestionBank(true, examId);
  let selected = all;
  if (input.mode === "general") {
    const blockId = input.blockId ? integer(input.blockId, "Номер блока", 1, 2147483647) : null;
    const from = input.from ? integer(input.from, "Начало диапазона", 1, 2147483647) : 1;
    const to = input.to ? integer(input.to, "Конец диапазона", 1, 2147483647) : 2147483647;
    if (from > to) throw new PortalError("Начало диапазона не может быть больше его конца.");
    selected = all.filter((q) => (!blockId || q.blockId === blockId) && q.number >= from && q.number <= to);
  } else {
    const amount = integer(input.perBlock ?? 2, "Вопросов из каждого блока", 1, 100);
    selected = [];
    for (const blockId of new Set(all.map((q) => q.blockId))) {
      const group = all.filter((q) => q.blockId === blockId);
      if (group.length < amount) throw new PortalError(`В блоке № ${blockId} только ${group.length} вопросов. Уменьшите размер билета.`);
      for (let i = group.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [group[i], group[j]] = [group[j], group[i]]; }
      selected.push(...group.slice(0, amount));
    }
  }
  if (!selected.length) throw new PortalError("По выбранным условиям нет вопросов. Измените диапазон или блок.");
  if (selected.some((q) => q.answers.length < 2 || q.answers.filter((a) => a.correct).length !== 1)) throw new PortalError("Банк вопросов содержит ошибку. Обратитесь к администратору.", 409);
  const timer = integer(input.timerMinutes ?? 0, "Время теста", 0, 180);
  const id = crypto.randomUUID();
  await db.insert(attempts).values({ id, visitorId, fullName, mode: input.mode, snapshot: selected, total: selected.length, timeLimit: timer * 60, examId });
  return { id };
}
type AttemptRow = typeof attempts.$inferSelect;
function publicAttempt(row: AttemptRow, examName: string | null = null): AttemptData {
  return {
    examId: row.examId, examName,
    id: row.id, fullName: row.fullName, mode: row.mode, status: row.status,
    startedAt: row.startedAt.toISOString(), finishedAt: row.finishedAt?.toISOString() ?? null,
    questions: row.snapshot.map((q) => ({ ...q, answers: q.answers.map(({ correct, ...a }) => ({ ...a, ...(row.status === "completed" ? { correct } : {}) })) })),
    responses: row.responses, total: row.total, correctCount: row.correctCount,
    percentage: Math.round(row.correctCount / row.total * 100), timeLimit: row.timeLimit,
  };
}
export async function accessAttempt(id: string, visitorId?: string, admin = false, action?: "answer" | "finish", input?: Record<string, unknown>): Promise<AttemptData> {
  if (!/^[\da-f]{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4}-[\da-f]{12}$/i.test(id)) throw new PortalError("Тест не найден.", 404);
  return db.transaction(async (tx) => {
    const [row] = await tx.select().from(attempts).where(eq(attempts.id, id)).for("update");
    const examRow = row?.examId ? (await tx.select({ name: exams.name }).from(exams).where(eq(exams.id, row.examId)))[0] : null;
    if (!row || (!admin && row.visitorId !== visitorId)) throw new PortalError("Тест не найден в вашей сессии.", 404);
    const expired = row.timeLimit > 0 && Date.now() >= row.startedAt.getTime() + row.timeLimit * 1000;
    if (row.status === "active" && (action === "finish" || expired)) {
      row.status = "completed";
      row.finishedAt = expired ? new Date(row.startedAt.getTime() + row.timeLimit * 1000) : new Date();
      row.correctCount = row.snapshot.filter((q) => q.answers.some((a) => a.correct && a.id === row.responses[q.id])).length;
      await tx.update(attempts).set({ status: row.status, finishedAt: row.finishedAt, correctCount: row.correctCount }).where(eq(attempts.id, id));
    } else if (action === "answer" && row.status === "active") {
      const questionId = Number(input?.questionId), answerId = Number(input?.answerId);
      const q = row.snapshot.find((q) => q.id === questionId);
      if (!q?.answers.some((a) => a.id === answerId)) throw new PortalError("Выбранный ответ не относится к вопросу.");
      row.responses = { ...row.responses, [questionId]: answerId };
      await tx.update(attempts).set({ responses: row.responses }).where(eq(attempts.id, id));
    }
    return publicAttempt(row, examRow?.name ?? null);
  });
}
export async function listResults(params: URLSearchParams, visitorId?: string): Promise<ResultRow[]> {
  const conditions = [eq(attempts.status, "completed")];
  if (visitorId) conditions.push(eq(attempts.visitorId, visitorId));
  const name = params.get("name")?.trim();
  if (name) conditions.push(ilike(attempts.fullName, `%${name.replace(/[\\%_]/g, "\\$&")}%`));
  for (const key of ["from", "to"]) {
    const value = params.get(key);
    if (!value) continue;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || Number.isNaN(Date.parse(value))) throw new PortalError("Укажите корректный период.");
    const date = new Date(`${value}T00:00:00+02:00`);
    if (key === "from") conditions.push(gte(attempts.finishedAt, date));
    else conditions.push(lt(attempts.finishedAt, new Date(date.getTime() + 86400000)));
  }
  const exam = params.get("exam");
  if (exam) conditions.push(eq(attempts.examId, integer(exam, "Идентификатор теста", 1, 2147483647)));
  if (params.get("from") && params.get("to") && params.get("from")! > params.get("to")!) throw new PortalError("Начало периода позже его окончания.");
  const rows = await db.select({ id: attempts.id, fullName: attempts.fullName, mode: attempts.mode, startedAt: attempts.startedAt, finishedAt: attempts.finishedAt, total: attempts.total, correctCount: attempts.correctCount, examName: exams.name }).from(attempts).leftJoin(exams, eq(attempts.examId, exams.id)).where(and(...conditions)).orderBy(desc(attempts.finishedAt));
  return rows.map((r) => ({ ...r, startedAt: r.startedAt.toISOString(), finishedAt: r.finishedAt?.toISOString() ?? null, percentage: Math.round(r.correctCount / r.total * 100), examName: r.examName ?? null }));
}
