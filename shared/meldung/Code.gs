/**
 * Koyomi: nimmt Meldungen aus calendar.craftkai.com/melden/ an und schickt sie als E-Mail.
 * Google Apps Script. Bereitstellen als Web-App: „Ausführen als: Ich“, „Zugriff: Jeder“.
 * Das Skript darf nur E-Mails senden. Es liest kein Postfach und speichert keine Meldungen.
 */
var EMPFAENGER = 'support@craftkai.com';
var MAX_PRO_TAG = 60;
var MIN_MS = 4000; // so schnell füllt kein Mensch das Formular aus
var FELDER = [['land', 'Land', 20], ['titel', 'Titel', 160], ['beginn', 'Beginn', 10], ['ende', 'Ende', 10], ['stadt', 'Stadt', 80], ['ort', 'Ort und Adresse', 160], ['link', 'Offizielle Seite', 400], ['text', 'Worum geht es?', 600]];

function doPost(e) {
  try {
    var p = (e && e.parameter) || {};
    if (p.website) return antwort(true); // Feld ist für Menschen unsichtbar, nur Spam-Programme füllen es aus
    if (!(Number(p.zeit) >= MIN_MS)) return antwort(false); // zu schnell, oder am Formular vorbei gesendet
    var v = {};
    FELDER.forEach(function (f) { v[f[0]] = sauber(p[f[0]], f[2]); });
    var mail = sauber(p.mail, 120), tag = /^\d{4}-\d{2}-\d{2}$/;
    if (!v.titel || !v.stadt || !tag.test(v.beginn) || (v.ende && !tag.test(v.ende)) || !/^https?:\/\/[^\s.]+\.\S+$/.test(v.link)) return antwort(false);
    if (mail && !/^[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+$/.test(mail)) mail = '';
    var speicher = CacheService.getScriptCache(), marke = 'm' + kurz([v.titel, v.beginn, v.stadt, v.link].join('|').toLowerCase());
    if (speicher.get(marke)) return antwort(true); // dieselbe Meldung kam in den letzten 6 Stunden schon an
    if (!nochPlatz()) return antwort(false);
    v.land = v.land === 'jp' ? 'Japan' : 'Deutschland';
    var zeilen = FELDER.filter(function (f) { return v[f[0]]; }).map(function (f) { return f[1] + ': ' + v[f[0]]; });
    zeilen.push('', 'E-Mail für Rückfragen: ' + (mail || 'nicht angegeben'), 'Sprache der Meldung: ' + ({ en: 'Englisch', ja: 'Japanisch' }[p.sprache] || 'Deutsch'));
    var m = { to: EMPFAENGER, subject: 'Termin für den Kalender: ' + v.titel, body: zeilen.join('\n'), name: 'Koyomi Meldeformular' };
    if (mail) m.replyTo = mail;
    MailApp.sendEmail(m);
    speicher.put(marke, '1', 21600);
    return antwort(true);
  } catch (err) {
    console.error(err);
    return antwort(false);
  }
}

function sauber(s, max) { return String(s == null ? '' : s).replace(/[\u0000-\u001f\u007f\s]+/g, ' ').trim().slice(0, max); }

function kurz(s) { var a = 5381, b = 52711; for (var i = 0; i < s.length; i++) { a = (a * 33 ^ s.charCodeAt(i)) >>> 0; b = (b * 31 ^ s.charCodeAt(i)) >>> 0; } return a.toString(36) + b.toString(36); }

function nochPlatz() {
  var schloss = LockService.getScriptLock();
  schloss.waitLock(10000);
  try {
    var s = PropertiesService.getScriptProperties(), heute = new Date().toISOString().slice(0, 10), z = (s.getProperty('zaehler') || '').split('|'), n = z[0] === heute ? Number(z[1]) : 0;
    if (n >= MAX_PRO_TAG) return false;
    s.setProperty('zaehler', heute + '|' + (n + 1));
    return true;
  } finally { schloss.releaseLock(); }
}

function antwort(ok) { return ContentService.createTextOutput(JSON.stringify({ ok: ok })).setMimeType(ContentService.MimeType.JSON); }

/** Einmal von Hand starten: Google fragt dann nach der Erlaubnis zum Senden, danach kommt eine Testmail an. */
function testmail() { doPost({ parameter: { land: 'jp', titel: 'Testmeldung', beginn: '2027-05-01', stadt: 'Kyoto', link: 'https://example.org/', sprache: 'de', zeit: '9999' } }); }
