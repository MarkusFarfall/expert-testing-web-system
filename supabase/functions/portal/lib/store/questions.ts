// Вопросы: чтение банка, правка, удаление и массовые действия.
import { db } from "../db.ts";
import { answers, exams, questions, settings } from "../schema.ts";
import { and, asc, eq, inArray, sql } from "../drizzle.ts";
import type { QuestionData } from "../types.ts";
import { backupBank } from "./backups.ts";
import { ensureSeed } from "./bootstrap.ts";
import { PortalError } from "./errors.ts";
import { integer } from "./validation.ts";
export async function getQuestionBank(withCorrect = false, examId?: number): Promise<QuestionData[]> {
  await ensureSeed();
  const qs = await db.select().from(questions).where(examId !== undefined ? eq(questions.examId, examId) : sql`true`).orderBy(asc(questions.blockId), asc(questions.number));
  const ans = await db.select().from(answers).orderBy(asc(answers.number));
  const grouped = new Map<number, QuestionData["answers"]>();
  for (const a of ans) {
    if (!grouped.has(a.questionId)) grouped.set(a.questionId, []);
    grouped.get(a.questionId)!.push({ id: a.id, text: a.text, number: a.number, ...(withCorrect ? { correct: a.correct === 1 } : {}) });
  }
  return qs.map((q) => ({ ...q, answers: grouped.get(q.id) ?? [] }));
}
/** Массовые действия над вопросами одного теста: удаление, перенос в блок, перенос в другой тест. */
export async function bulkQuestions(input: Record<string, unknown>) {
  const examId = integer(input?.examId, "Тест", 1, 2147483647);
  const action = input?.action;
  if (action !== "delete" && action !== "move-block" && action !== "move-exam") throw new PortalError("Выберите действие.");
  const rawIds = Array.isArray(input?.ids) ? input.ids : [];
  const ids = [...new Set(rawIds.map((value) => Number(value)))].filter((value) => Number.isSafeInteger(value) && value > 0);
  if (!ids.length) throw new PortalError("Не выбрано ни одного вопроса.");
  if (ids.length > 500) throw new PortalError("За один раз можно обработать не более 500 вопросов.");
  const [exam] = await db.select().from(exams).where(eq(exams.id, examId));
  if (!exam) throw new PortalError("Тест не найден.", 404);

  if (action === "delete") {
    const backupId = await backupBank(examId, `Массовое удаление вопросов (${ids.length})`);
    let removed = 0;
    await db.transaction(async (tx) => {
      await tx.execute(sql`select pg_advisory_xact_lock(82341)`);
      const rows = await tx.delete(questions).where(and(eq(questions.examId, examId), inArray(questions.id, ids))).returning({ id: questions.id });
      removed = rows.length;
      if (removed) await tx.update(settings).set({ value: new Date().toISOString() }).where(eq(settings.key, "bank_updated"));
    });
    if (!removed) throw new PortalError("Вопросы не найдены — возможно, они уже удалены.", 404);
    return { ok: true, action, count: removed, backupId, message: `Удалено вопросов: ${removed}.${backupId ? ` Сохранена копия банка № ${backupId} — восстановить можно во вкладке «Тесты (банки)».` : ""}` };
  }

  if (action === "move-block") {
    const blockId = integer(input?.blockId, "Номер блока", 1, 2147483647);
    let moved = 0, skipped = 0;
    await db.transaction(async (tx) => {
      await tx.execute(sql`select pg_advisory_xact_lock(82341)`);
      const rows = await tx.select({ id: questions.id, blockId: questions.blockId, number: questions.number })
        .from(questions).where(and(eq(questions.examId, examId), inArray(questions.id, ids)))
        .orderBy(asc(questions.blockId), asc(questions.number));
      if (!rows.length) throw new PortalError("Вопросы не найдены.", 404);
      const moving = rows.filter((r) => r.blockId !== blockId);
      skipped = rows.length - moving.length;
      if (!moving.length) return;
      const [maxRow] = await tx.select({ value: sql<number>`coalesce(max(${questions.number}), 0)`.mapWith(Number) })
        .from(questions).where(and(eq(questions.examId, examId), eq(questions.blockId, blockId)));
      let next = Number(maxRow?.value ?? 0);
      for (const r of moving) { next += 1; await tx.update(questions).set({ blockId, number: next }).where(eq(questions.id, r.id)); }
      moved = moving.length;
      await tx.update(settings).set({ value: new Date().toISOString() }).where(eq(settings.key, "bank_updated"));
    });
    if (!moved) return { ok: true, action, count: 0, message: `Все выбранные вопросы уже в блоке № ${blockId}.` };
    return { ok: true, action, count: moved, skipped, message: `Перенесено в блок № ${blockId}: ${moved}${skipped ? ` (${skipped} уже были в нём)` : ""}.` };
  }

  const targetExamId = integer(input?.targetExamId, "Тест назначения", 1, 2147483647);
  if (targetExamId === examId) throw new PortalError("Выберите другой тест для переноса.");
  const [target] = await db.select().from(exams).where(eq(exams.id, targetExamId));
  if (!target) throw new PortalError("Тест, куда переносятся вопросы, не найден.", 404);
  const rawBlock = input?.blockId;
  const fixedBlock = rawBlock === undefined || rawBlock === null || rawBlock === "" ? null : integer(rawBlock, "Номер блока", 1, 2147483647);
  let moved = 0;
  await db.transaction(async (tx) => {
    await tx.execute(sql`select pg_advisory_xact_lock(82341)`);
    const rows = await tx.select({ id: questions.id, blockId: questions.blockId, number: questions.number })
      .from(questions).where(and(eq(questions.examId, examId), inArray(questions.id, ids)))
      .orderBy(asc(questions.blockId), asc(questions.number));
    if (!rows.length) throw new PortalError("Вопросы не найдены.", 404);
    const maxRows = await tx.select({ blockId: questions.blockId, value: sql<number>`max(${questions.number})`.mapWith(Number) })
      .from(questions).where(eq(questions.examId, targetExamId)).groupBy(questions.blockId);
    const nextByBlock = new Map<number, number>(maxRows.map((r) => [Number(r.blockId), Number(r.value)]));
    for (const r of rows) {
      const block = fixedBlock ?? r.blockId;
      const next = (nextByBlock.get(block) ?? 0) + 1;
      nextByBlock.set(block, next);
      await tx.update(questions).set({ examId: targetExamId, blockId: block, number: next }).where(eq(questions.id, r.id));
      moved += 1;
    }
    await tx.update(settings).set({ value: new Date().toISOString() }).where(eq(settings.key, "bank_updated"));
  });
  return { ok: true, action, count: moved, message: `Перенесено вопросов: ${moved} → тест «${target.name}».` };
}
export async function saveQuestion(input: Record<string, unknown>, id?: number) {
  if (id !== undefined && (!Number.isSafeInteger(id) || id < 1)) throw new PortalError("Некорректный идентификатор вопроса.");
  const text = typeof input.text === "string" ? input.text.trim() : "";
  if (!text || text.length > 10000) throw new PortalError("Введите текст вопроса (до 10 000 символов).");
  const blockId = integer(input.blockId, "Номер блока", 1, 2147483647);
  const number = integer(input.number, "Номер вопроса", 1, 2147483647);
  if (!Array.isArray(input.answers) || input.answers.length < 2 || input.answers.length > 20) throw new PortalError("Укажите от 2 до 20 вариантов ответа.");
  const options = input.answers.map((a: unknown, n: number) => {
    if (!a || typeof a !== "object" || !("text" in a) || typeof a.text !== "string" || !a.text.trim() || a.text.length > 10000) throw new PortalError(`Заполните вариант ответа № ${n + 1}.`);
    const text = a.text.trimStart().replace(/^\d+\.\s+/, "").trim();
    if (!text) throw new PortalError(`Вариант ответа № ${n + 1} пуст после удаления нумерации.`);
    return { text, correct: "correct" in a && a.correct === true ? 1 : null, number: n + 1 };
  });
  if (options.filter((a) => a.correct === 1).length !== 1) throw new PortalError("Отметьте ровно один правильный ответ.");
  return db.transaction(async (tx) => {
    await tx.execute(sql`select pg_advisory_xact_lock(82341)`);
    let examId: number;
    if (id) {
      const [existing] = await tx.select().from(questions).where(eq(questions.id, id));
      if (!existing) throw new PortalError("Вопрос не найден.", 404);
      examId = existing.examId;
    } else {
      examId = integer(input.examId, "Идентификатор теста", 1, 2147483647);
      if (!(await tx.select({ id: exams.id }).from(exams).where(eq(exams.id, examId))).length) throw new PortalError("Выбранный тест не найден.", 404);
    }
    const duplicate = await tx.select().from(questions).where(and(eq(questions.examId, examId), eq(questions.blockId, blockId), eq(questions.number, number)));
    if (duplicate.some((q) => q.id !== id)) throw new PortalError("В этом блоке уже есть вопрос с таким порядковым номером.", 409);
    if (id) {
      await tx.update(questions).set({ text, blockId, number }).where(eq(questions.id, id));
      await tx.delete(answers).where(eq(answers.questionId, id));
    } else {
      const [last] = await tx.select({ id: sql<number>`coalesce(max(${questions.id}), 0)` }).from(questions);
      id = Number(last.id) + 1;
      await tx.insert(questions).values({ id, examId, text, blockId, number });
    }
    const [lastAnswer] = await tx.select({ id: sql<number>`coalesce(max(${answers.id}), 0)` }).from(answers);
    await tx.insert(answers).values(options.map((a, i) => ({ ...a, id: Number(lastAnswer.id) + i + 1, questionId: id! })));
    await tx.insert(settings).values({ key: "bank_updated", value: new Date().toISOString() }).onConflictDoUpdate({ target: settings.key, set: { value: new Date().toISOString() } });
    return { id };
  });
}
export async function deleteQuestion(id: number) {
  if (!Number.isSafeInteger(id) || id < 1) throw new PortalError("Некорректный номер вопроса.");
  await db.transaction(async (tx) => {
    await tx.execute(sql`select pg_advisory_xact_lock(82341)`);
    const deleted = await tx.delete(questions).where(eq(questions.id, id)).returning();
    if (!deleted.length) throw new PortalError("Вопрос не найден.", 404);
    await tx.update(settings).set({ value: new Date().toISOString() }).where(eq(settings.key, "bank_updated"));
  });
  return { ok: true };
}
