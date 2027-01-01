// Looks once a day whether Atlas's newest backup reached Google Drive, and emails you when it did not, and once a month to say it still watches. SAFE-03.
// Google Apps Script. It runs in your own Google account, on Google's computers, so it also works while your computer is off.
// It reads names, sizes and upload times in the folder, never what a file holds.
//
// To set it up:
// 1. At script.google.com, signed in to the account that holds the copies, make a New project, "Atlas backup watch".
// 2. Replace everything in Code.gs with this file.
// 3. Under Project Settings (the gear) tick Show "appsscript.json". Back in the editor open that file, put a comma after its
//    last line inside the outer braces, and paste the oauthScopes list of home/monitoring/drive_watch.json under it. This keeps the
//    access to Drive read only. Check that the time zone there is yours. Save.
// 4. Choose setUp beside Run, and press Run. Google asks you to allow it and warns that the app is not verified. It is your
//    own, so go on under Advanced. An email names the newest copy.
// 5. Choose trial and press Run. A second email, marked as a test, shows that a warning would reach you.
// To stop, delete the project there. SAFE-03 in docs/ai/specs says what it cannot tell.

// AtlasBackup is what Google Drive for desktop uploads from Windows, AtlasCopies what a Linux computer sends (SAFE-04).
var FOLDERS = ['AtlasBackup', 'AtlasCopies'];
var MAX_HOURS = 48;
var SHRUNK = 0.75;            // a newest copy below this share of the last good one is told
var AGAIN_DAYS = 7;           // one email, and another only after this long
var STILL_DAYS = 30;          // with no problem, one email this often, because a check that has stopped is also silent

function setUp() {
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('check').timeBased().everyDays(1).atHour(18).create();
  PropertiesService.getScriptProperties().deleteAllProperties();
  var found = newest();
  send('watching', found ? 'Watching. The newest copy is ' + found.name + ', uploaded ' + age(found) + ' hours ago, '
    + found.bytes + ' bytes. You will get an email if something is wrong, and one a month to say it still watches.' : 'Set up, but no finished copy was found in ' + FOLDERS.join(' or ') + '.');
  check();
}

// Sends one email as if every copy were too old, to prove that it reaches you. It changes nothing else.
function trial() {
  var found = newest();
  send('test, nothing is wrong', found ? 'The newest copy is ' + found.name + ', uploaded ' + age(found) + ' hours ago.' : 'No finished copy was found.', true);
}

function check() {
  var props = PropertiesService.getScriptProperties();
  var found;
  try {
    found = newest();
  } catch (e) {
    var failed = Number(props.getProperty('failures') || 0) + 1;
    props.setProperty('failures', String(failed));
    if (failed >= 2) tell(props, 'drive', 'Google Drive could not be searched on ' + failed + ' days in a row, so nobody knows whether the backup arrives.');
    return;
  }
  props.deleteProperty('failures');
  var last = Number(props.getProperty('bytes') || 0);
  var why = 'Usual reasons: the computer was off, or Google Drive for desktop has stopped.';
  if (!found) return tell(props, 'none', 'There is no finished Atlas backup in Google Drive. ' + why);
  if (age(found) > MAX_HOURS) return tell(props, 'old', 'The newest Atlas backup in Google Drive is ' + Math.floor(age(found)) + ' hours old. ' + why);
  if (found.bytes < SHRUNK * last) return tell(props, 'small', 'The newest Atlas backup is much smaller than the last good one: '
    + found.bytes + ' bytes against ' + last + '. Check Atlas before older copies are gone.');
  props.setProperty('bytes', String(found.bytes));
  props.deleteProperty('told');
  if (Date.now() - Number(props.getProperty('heard') || 0) >= STILL_DAYS * 86400000) {
    send('still watching', 'All is well. The newest copy is ' + found.name + ', uploaded ' + age(found) + ' hours ago. If this monthly email stops, the check has stopped.');
  }
}

// Your own only: anyone can share a folder of this name with you, with made-up fresh files in it.
function mine(item) {
  var owner = item.getOwner();
  return !!owner && owner.getEmail() === Session.getEffectiveUser().getEmail();
}

// The latest uploaded atlas-DATE.db that has its .json beside it. Atlas writes the .json last.
function newest() {
  var folders = [], best = null;
  FOLDERS.forEach(function (name) {
    var named = DriveApp.getFoldersByName(name);
    while (named.hasNext()) folders.push(named.next());
  });
  for (var i = 0; i < folders.length; i++) {
    var folder = folders[i];
    if (!mine(folder)) continue;
    var files = folder.getFiles(), all = {};
    while (files.hasNext()) {
      var f = files.next();
      if (!f.isTrashed() && mine(f)) all[f.getName()] = f;
    }
    Object.keys(all).forEach(function (name) {
      if (!/^atlas-\d{8}-\d{6}\.db$/.test(name) || !all[name.replace(/db$/, 'json')]) return;
      var made = all[name].getDateCreated().getTime();
      if (!best || made > best.made) best = { name: name, made: made, bytes: all[name].getSize() };
    });
  }
  return best;
}

function age(found) { return Math.round((Date.now() - found.made) / 360000) / 10; }

function tell(props, kind, text) {
  var told = JSON.parse(props.getProperty('told') || 'null');
  if (told && told.kind === kind && Date.now() - told.at < AGAIN_DAYS * 86400000) return;
  send('check needed', text);
  props.setProperty('told', JSON.stringify({ kind: kind, at: Date.now() }));
}

// Every email shows that the script runs, so the monthly one waits from the last of any kind. A trial is the exception.
function send(subject, text, trying) {
  MailApp.sendEmail(Session.getEffectiveUser().getEmail(), 'Atlas backup: ' + subject, text);
  if (!trying) PropertiesService.getScriptProperties().setProperty('heard', String(Date.now()));
}
