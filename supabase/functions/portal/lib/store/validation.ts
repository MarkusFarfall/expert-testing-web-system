// Общая проверка входных данных.
import { PortalError } from "./errors.ts";
export function validateName(input: unknown) {
  const name = typeof input === "string" ? input.trim().replace(/\s+/g, " ") : "";
  if (name.length < 5 || name.length > 180 || name.split(" ").length < 2 || !/^[\p{L}\s.'’\-]+$/u.test(name)) throw new PortalError("Укажите фамилию и имя; отчество — при наличии.");
  return name;
}
export function integer(input: unknown, name: string, min: number, max: number) {
  const value = Number(input);
  if (!Number.isSafeInteger(value) || value < min || value > max) throw new PortalError(`${name}: допустимое значение от ${min} до ${max}.`);
  return value;
}
