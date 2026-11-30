// Публичный вход слоя данных. Реализация разнесена по модулям в ./store/:
// errors, bootstrap, validation, exams, backups, overview, questions, attempts.
// Импортируйте отсюда, чтобы не зависеть от внутренней раскладки.
export { PortalError } from "./store/errors.ts";
export { ensureSeed } from "./store/bootstrap.ts";
export { validateName } from "./store/validation.ts";
export { listExams, createExam, updateExam, deleteExam } from "./store/exams.ts";
export { backupBank, listBackups, restoreBackup, deleteBackup } from "./store/backups.ts";
export { getOverview } from "./store/overview.ts";
export { getQuestionBank, bulkQuestions, saveQuestion, deleteQuestion } from "./store/questions.ts";
export { createAttempt, accessAttempt, listResults } from "./store/attempts.ts";
