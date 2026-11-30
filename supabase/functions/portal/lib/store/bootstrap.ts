// Первичная инициализация пустой базы (демо-банк и служебные настройки).
import { db } from "../db.ts";
import { answers, attempts, exams, questions, settings } from "../schema.ts";
import { count, eq, sql } from "../drizzle.ts";
import { seedBank } from "../seed.ts";
let ready: Promise<void> | undefined;
export function ensureSeed() {
  if (!ready) ready = initSeed().catch((error) => { ready = undefined; throw error; });
  return ready;
}
async function initSeed() {
  // Быстрый путь: база уже инициализирована — не берём блокировку и не открываем транзакцию.
  const flag = await db.select({ value: settings.value }).from(settings).where(eq(settings.key, "initialized"));
  if (flag.length) return;
  await db.transaction(async (tx) => {
    await tx.execute(sql`select pg_advisory_xact_lock(82341)`);
    if ((await tx.select().from(settings).where(eq(settings.key, "initialized"))).length) return;
    const existing = await tx.select({ value: count() }).from(questions);
    const [defaultExam] = await tx.insert(exams).values({ name: "Учебный банк", description: "Демонстрационные вопросы платформы" }).onConflictDoNothing().returning({ id: exams.id });
    const examId = defaultExam?.id ?? (await tx.select({ id: exams.id }).from(exams).where(eq(exams.name, "Учебный банк")))[0].id;
    await tx.update(questions).set({ examId }).where(sql`${questions.examId} is null`);
    await tx.update(attempts).set({ examId }).where(sql`${attempts.examId} is null`);
    if (!existing[0].value) {
      const numbers: Record<number, number> = {};
      const qRows = seedBank.map(([blockId, text], i) => ({ id: i + 1, examId, text, blockId, number: numbers[blockId] = (numbers[blockId] || 0) + 1 }));
      await tx.insert(questions).values(qRows);
      let aid = 0;
      await tx.insert(answers).values(seedBank.flatMap(([, , options, correct], i) => options.map((text, n) => ({ id: ++aid, questionId: i + 1, text, number: n + 1, correct: n === correct ? 1 : null }))));
    }
    await tx.insert(settings).values([
      { key: "initialized", value: "1" },
      { key: "bank_updated", value: new Date().toISOString() },
      { key: "demo_bank", value: existing[0].value ? "0" : "1" },
    ]).onConflictDoNothing();
  });
}
