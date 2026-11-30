// Ошибка предметной области: сообщение пользователю и HTTP-статус.
export class PortalError extends Error {
  constructor(message: string, public status = 400, public details?: string[]) { super(message); }
}
