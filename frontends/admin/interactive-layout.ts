export const interactiveLayout = `
  <section class="interactive-tests" aria-labelledby="interactive-title">
    <h2 id="interactive-title">Interaktive Tests</h2>
    <p>Mit dem eigenen Mock-Freelancer, Admin und Kunden Schritt für Schritt bis zur aktiven Liveseite.</p>
    <p>Interaktiv sind beliebig viele Promptupdates möglich. Der Lauf endet erst mit „Bereinigen“.
      Vollautomatisch werden die verschiedenen Wege nacheinander geprüft und die eigenen Daten bereinigt.</p>
    <p>Nur Zahlung und externer Mailversand sind simuliert. Rechnungen, Website-Erstellung und Veröffentlichungen sind echt.</p>
    <div class="form-row">
      <label for="interactive-mode">Betriebsart</label>
      <select id="interactive-mode">
        <option value="INTERACTIVE">Interaktiv mit Haltepunkten</option>
        <option value="AUTOMATIC">Vollautomatisch mit allen Zweigen</option>
      </select>
      <button id="interactive-start" type="button">Test starten</button>
      <button id="interactive-refresh" type="button">Aktualisieren</button>
    </div>
    <p id="interactive-status" role="status" aria-live="polite"></p>
    <div id="interactive-runs"></div>
  </section>`;
