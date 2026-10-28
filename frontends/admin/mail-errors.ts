const errors: Record<string, string> = {
  DomainPublishError: "Domainvorgabe und DNS-/HTTPS-Übernahme prüfen; danach den Auftrag erneut starten.",
  DomainRepositoryConflict: "Domainvorgaben im Website-DevOps-Repository widersprechen dem aktuellen Auftrag.",
  DomainReceiptError: "Vertrauenswürdiger Übernahmenachweis des Domain-Controllers fehlt oder ist ungültig.",
  PaymentDataError: "Gespeicherte Zahlungsdaten prüfen; der Auftrag benötigt eine Klärung.",
  BankConfigurationError: "Bankzugang und Kontokonfiguration prüfen.",
  BankProviderError: "Bankabruf fehlgeschlagen; erneuter Versuch folgt gemäß Auftragsstatus.",
  BankAuthorizationRequired: "Bankanmeldung oder persönliche Freigabe prüfen; danach den Auftrag erneut starten.",
  BankSnapshotConflict: "Bankbestand widerspricht gespeicherten Buchungen; vor dem Neustart manuell prüfen.",
  BankDataError: "Format der Bankumsätze konnte nicht sicher verarbeitet werden.",
  BankAlreadyRunning: "Für dieses Konto läuft bereits ein Bankabruf.",
  MailConfigurationError: "Gmail-Zugang fehlt oder ist ungültig.",
  MailProviderError: "Gmail-Anfrage fehlgeschlagen.",
  MailContextUnavailable: "Freigabe, Empfänger oder Mailinhalt prüfen.",
  MailDeliveryUncertain: "Postfach prüfen; die Nachricht wird nicht automatisch nochmals gesendet.",
};

export function mailError(value: string | null): string {
  return value ? (errors[value] ?? value) : "—";
}
