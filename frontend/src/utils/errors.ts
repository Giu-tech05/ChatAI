export function getErrorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Operazione non riuscita.'
}
