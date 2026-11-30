// Тесты (банки вопросов): список, создание, переименование, удаление.
import { db } from "../db.ts";
import { exams, questions } from "../schema.ts";
import { asc, count, eq, sql } from "../drizzle.ts";
import type { ExamData } from "../types.ts";
import { backupBank } from "./backups.ts";
import { ensureSeed } from "./bootstrap.ts";
import { PortalError } from "./errors.ts";
export async function listExams(): Promise<ExamData[]> {
  await ensureSeed();
  const rows = await db.select({
    id: exams.id, name: exams.name, description: exams.description,
    questionCount: count(questions.id),
    blockCount: sql<number>`count(distinct ${questions.blockId})`.mapWith(Number),
  }).from(exams).leftJoin(questions, eq(questions.examId, exams.id)).groupBy(exams.id).orderBy(asc(exams.id));
  return rows.map((r) => ({ ...r, questionCount: Number(r.questionCount), blockCount: Number(r.blockCount) }));
}
function examName(input: unknown) {
  const name = typeof input === "string" ? input.trim().replace(/\s+/g, " ") : "";
  if (name.length < 3 || name.length > 180) throw new PortalError("Название теста: от 3 до 180 символов.");
  return name;
}
export async function createExam(input: Record<string, unknown>): Promise<ExamData> {
  const name = examName(input.name);
  const description = typeof input.description === "string" ? input.description.trim().slice(0, 500) : "";
  const [exam] = await db.insert(exams).values({ name, description }).onConflictDoNothing().returning();
  if (!exam) throw new PortalError("Тест с таким названием уже существует.", 409);
  return { id: exam.id, name: exam.name, description: exam.description, questionCount: 0, blockCount: 0 };
}
export async function updateExam(id: number, input: Record<string, unknown>) {
  if (!Number.isSafeInteger(id) || id < 1) throw new PortalError("Некорректный идентификатор теста.");
  const [exam] = await db.select().from(exams).where(eq(exams.id, id));
  if (!exam) throw new PortalError("Тест не найден.", 404);
  const patch: { name?: string; description?: string } = {};
  if (input.name !== undefined) patch.name = examName(input.name);
  if (input.description !== undefined) patch.description = typeof input.description === "string" ? input.description.trim().slice(0, 500) : "";
  if (Object.keys(patch).length) await db.update(exams).set(patch).where(eq(exams.id, id));
  return { ok: true };
}
export async function deleteExam(id: number) {
  if (!Number.isSafeInteger(id) || id < 1) throw new PortalError("Некорректный идентификатор теста.");
  const backupId = await backupBank(id, "Удаление теста");
  const deleted = await db.delete(exams).where(eq(exams.id, id)).returning();
  if (!deleted.length) throw new PortalError("Тест не найден.", 404);
  return { ok: true, backupId };
}
