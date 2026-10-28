const errors: Record<string, string> = {
  MailConfigurationError: "Gmail-Zugang fehlt oder ist ungültig.",
  MailProviderError: "Gmail-Anfrage fehlgeschlagen.",
  MailContextUnavailable: "Freigabe, Empfänger oder Mailinhalt prüfen.",
  MailDeliveryUncertain: "Postfach prüfen; die Nachricht wird nicht automatisch nochmals gesendet.",
};

export function mailError(value: string | null): string {
  return value ? (errors[value] ?? value) : "—";
}
