const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');
const model = {};
vm.runInNewContext(readFileSync(join(__dirname, '..', 'BoardsModel.js'), 'utf8')
  .replace(/^\.pragma.*$/m, ''), model);

test('catalog is supplied by board discovery, including Arduino Uno', () => {
  const scan = model.parseScan(JSON.stringify({ok: true, boards: [], supported_boards: ['Arduino Uno']}));
  assert.equal(scan.supportedBoards[0], 'Arduino Uno');
  assert.equal(model.parseScan('{"ok":true}').supportedBoards.length, 0);
});

test('catalog display does not override empty-widget visibility', () => {
  for (const connected of [false, true]) {
    for (const showEmpty of [false, true]) {
      for (const setupProblem of [false, true]) {
        for (const showCatalog of [false, true]) {
          const scan = model.parseScan(JSON.stringify({
            ok: true, boards: connected ? [{board_type: 'arduino_uno'}] : [],
            supported_boards: showCatalog ? ['Arduino Uno'] : []
          }));
          assert.equal(model.widgetVisible(scan.boards, showEmpty, setupProblem),
            connected || showEmpty || setupProblem);
        }
      }
    }
  }
});

test('hidden unknown adapters count as no visible boards', () => {
  const visible = model.visibleBoards([{board_type: 'unknown'}], true);
  assert.equal(model.widgetVisible(visible, false, false), false);
});

test('status output tolerates garbage and a missing config', () => {
  // Parsed only after the script has finished: empty output is a failure to
  // show, not "Checking targets…" for good.
  const silent = model.parseStatus('');
  assert.equal(silent.checked, true);
  assert.equal(silent.ok, false);
  assert.equal(silent.error, 'no output');
  const bad = model.parseStatus('not json');
  assert.equal(bad.checked, true);
  assert.equal(bad.ok, false);
  assert.equal(model.targetRows(null).length, 0);
});

test('target rows list only configured families and mark disabled ones', () => {
  const rows = model.targetRows({
    pi: ['lab-pi.local'], jetson: [],
    ming: {allow: false, mqtt: ['stack'], influxdb: [], nodered: [], grafana: []},
    weintek: {allow: true, opcua: 1, mqtt: ['hmi.local:8883']}
  });
  assert.deepEqual([...rows.map((row) => row.label)], ['Raspberry Pi', 'MING stack', 'Weintek HMI']);
  assert.equal(rows[1].off, true);
  assert.equal(rows[2].off, false);
  assert.equal(rows[2].detail, 'mqtt: hmi.local:8883 · opc ua: 1 endpoint');
});

test('audit line names the broken record', () => {
  assert.equal(model.auditText({ok: true, records: 1}), 'Audit log: intact, 1 record');
  assert.match(model.auditText({ok: false, broken_at_line: 7, reason: 'x'}), /broken at line 7/);
  assert.equal(model.auditText(null), 'Audit log: not checked');
});

const uno = {port: '/dev/ttyACM0', vid: '2341', pid: '0043', serial: 'A1', board_type: 'arduino_uno'};
const clone = {port: '/dev/ttyUSB0', vid: '1a86', pid: '7523', serial: null, board_type: 'unknown'};

test('boards present at shell start are not announced', () => {
  const first = model.trackArrivals({}, [uno], 1000, true, false);
  assert.equal(first.arrived.length, 0);
  assert.ok(Object.keys(first.seen).length === 1);
});

test('a newly plugged board is announced once', () => {
  let state = model.trackArrivals({}, [], 1000, false, false);
  state = model.trackArrivals(state.seen, [uno], 6000, false, true);
  assert.equal(JSON.stringify(state.arrived.map((b) => b.port)), '["/dev/ttyACM0"]');
  state = model.trackArrivals(state.seen, [uno], 11000, false, true);
  assert.equal(state.arrived.length, 0);
});

test('a reset or reflash inside the grace window is not an arrival', () => {
  let state = model.trackArrivals({}, [uno], 0, false, true);
  state = model.trackArrivals(state.seen, [], 5000, false, true);
  state = model.trackArrivals(state.seen, [{...uno, port: '/dev/ttyACM1'}], 9000, false, true);
  assert.equal(state.arrived.length, 0, 'same serial on a new port is the same board');
  state = model.trackArrivals(state.seen, [], 10000, false, true);
  state = model.trackArrivals(state.seen, [uno], 10000 + model.ARRIVAL_GRACE_MS + 1, false, true);
  assert.equal(state.arrived.length, 1, 'gone longer than the grace window counts as plugged in again');
});

test('unknown adapters are announced only when asked', () => {
  const seen = model.trackArrivals({}, [], 0, false, false).seen;
  assert.equal(model.trackArrivals(seen, [clone], 1000, false, true).arrived.length, 0);
  assert.equal(model.trackArrivals(seen, [clone], 1000, true, true).arrived.length, 1);
});

test('only plain tty ports ever reach a helper command', () => {
  const seen = model.trackArrivals({}, [], 0, true, false).seen;
  const hostile = [
    {...uno, serial: 'x1', port: '/dev/ttyACM0; rm -rf ~'},
    {...uno, serial: 'x2', port: "/dev/ttyACM0' $(id)"},
    {...uno, serial: 'x3', port: '/dev/serial/by-id/usb-evil'},
    {...uno, serial: 'x4', port: '/dev/ttyS0'},
  ];
  assert.equal(model.trackArrivals(seen, hostile, 1000, true, true).arrived.length, 0);
  for (const board of hostile) assert.equal(model.canStartProject(board), false);
  assert.equal(model.canStartProject(uno), true);
});

test('boards without a serial are keyed by port', () => {
  assert.notEqual(model.boardKey({...clone, port: '/dev/ttyUSB0'}), model.boardKey({...clone, port: '/dev/ttyUSB1'}));
  assert.equal(model.boardKey({...uno, port: '/dev/ttyACM0'}), model.boardKey({...uno, port: '/dev/ttyACM3'}));
});

test('a journal label leads the board name', () => {
  assert.equal(model.shortName({friendly_name: 'Arduino Uno', label: 'greenhouse-node'}), 'greenhouse-node · Arduino Uno');
  assert.equal(model.shortName({friendly_name: 'Arduino Uno', label: null}), 'Arduino Uno');
  assert.ok(model.shortName({friendly_name: 'x'.repeat(60)}).length <= 40);
});

test('a bound board is named by its profile, with the label still in front', () => {
  const bound = {friendly_name: 'USB Serial', profile_name: 'LilyGO T-QT Pro'};
  assert.equal(model.shortName(bound), 'LilyGO T-QT Pro');
  assert.equal(model.shortName({...bound, label: 'desk'}), 'desk · LilyGO T-QT Pro');
  // The 40-character cut still applies.
  assert.ok(model.shortName({profile_name: 'x'.repeat(60)}).length <= 40);
  // With no label the monogram comes from the profile, after the same
  // vendor-prefix removal.
  for (const [name, letter] of [
    ['LilyGO T-QT Pro', 'T'], ['M5Stack Core2', 'C'], ['Heltec WiFi LoRa 32', 'W'], ['Waveshare Pico', 'P'],
  ]) {
    assert.equal(model.monogram({profile_name: name}), letter, name);
  }
  // Junk profile names change nothing.
  assert.equal(model.shortName({friendly_name: 'Arduino Uno', profile_name: 5}), 'Arduino Uno');
  assert.equal(model.monogram({profile_name: {}}), '•');
});

test('the row line gains the chip and display the scan now knows', () => {
  // A plain Uno row shows nothing new.
  assert.deepEqual([...model.boardFacts(uno)], []);
  assert.deepEqual([...model.boardFacts({chip: 'ESP32-S3'})], ['ESP32-S3']);
  // A bound board's model name already implies the chip; its display is shown
  // as its size only, not its controller.
  assert.deepEqual(
    [...model.boardFacts({chip: 'ESP32-S3', profile_name: 'LilyGO T-QT Pro', display: 'GC9107 128x128'})],
    ['display 128×128']);
  assert.deepEqual([...model.boardFacts({display: 'GC9107 128x128'})], ['display 128×128']);
  // A display string without a size gives no part.
  assert.deepEqual([...model.boardFacts({display: 'GC9107'})], []);
  // Junk values give no part; long ones are cut to 24 characters.
  assert.deepEqual([...model.boardFacts({chip: 5, display: {size: '128x128'}, profile_name: []})], []);
  assert.deepEqual([...model.boardFacts({chip: 'ESP32-S3', profile_name: 5})], ['ESP32-S3']);
  assert.deepEqual([...model.boardFacts({chip: 'x'.repeat(30)})], ['x'.repeat(24)]);
  assert.deepEqual([...model.boardFacts({display: '9'.repeat(30) + 'x9'})], ['display ' + '9'.repeat(16)]);
  assert.deepEqual([...model.boardFacts({chip: null, display: ''})], []);
  assert.deepEqual([...model.boardFacts({})], []);
});

test('a scan gap longer than the grace window re-primes instead of announcing', () => {
  let state = model.trackArrivals({}, [uno], 0, false, true, 0);
  const lastOk = 1000;
  // The scan script hung for two minutes; the board never left.
  state = model.trackArrivals(state.seen, [uno], lastOk + 2 * model.ARRIVAL_GRACE_MS, false, true, lastOk);
  assert.equal(state.arrived.length, 0);
  // Scans are regular again: a genuinely new board is announced.
  const later = lastOk + 2 * model.ARRIVAL_GRACE_MS + 5000;
  state = model.trackArrivals(state.seen, [uno, {...uno, serial: 'B2'}], later, false, true, later - 5000);
  assert.equal(state.arrived.length, 1);
});

test('arrivals keep working at the slowest scan interval the settings allow', () => {
  const interval = 60000;
  const grace = model.arrivalGraceMs(interval);
  let state = model.trackArrivals({}, [uno], 0, false, false, 0, grace);
  let last = 0;
  // Each good scan lands a little late, as a 60 s timer plus scan time does.
  for (let tick = 1; tick <= 3; tick++) {
    const now = tick * (interval + 400);
    state = model.trackArrivals(state.seen, [uno], now, false, true, last, grace);
    last = now;
  }
  const now = 4 * (interval + 400);
  state = model.trackArrivals(state.seen, [uno, {...uno, serial: 'NEW'}], now, false, true, last, grace);
  assert.equal(state.arrived.length, 1);
});

test('two boards that report the same serial are both tracked', () => {
  const a = {...clone, serial: '0001', port: '/dev/ttyUSB0', board_type: 'esp32'};
  const b = {...a, port: '/dev/ttyUSB1'};
  let state = model.trackArrivals({}, [a], 0, false, false);
  state = model.trackArrivals(state.seen, [a, b], 5000, false, true);
  assert.equal(JSON.stringify(state.arrived.map((x) => x.port)), '["/dev/ttyUSB1"]');
});

test('Pico BOOTSEL and HID boards are described, not flagged as permission errors', () => {
  const mounted = {kind: 'uf2_bootloader', port: '/run/media/me/RPI-RP2', volume: '/run/media/me/RPI-RP2', writable: true};
  const unmounted = {kind: 'uf2_bootloader', port: 'usb:1-2', volume: null, writable: false};
  const hid = {kind: 'hid', port: 'usb:1-3', writable: false};
  assert.equal(model.statusText(mounted), 'BOOTSEL, ready for UF2');
  assert.equal(model.portName(mounted), 'RPI-RP2');
  assert.equal(model.statusText(unmounted), 'BOOTSEL, not mounted');
  assert.equal(model.portName(unmounted), 'USB 1-2');
  assert.equal(model.statusText(hid), 'HID only, no serial port');
  for (const board of [mounted, unmounted, hid]) assert.equal(model.statusUrgent(board), false);
  assert.equal(model.statusUrgent({port: '/dev/ttyACM0', writable: false}), true);
  assert.equal(model.statusText({port: '/dev/ttyACM0', writable: false}), 'no access');
});

test('status capsules: a short word, a colour role, and the rest of the status', () => {
  const cases = [
    [{port: '/dev/ttyACM0', writable: true}, 'Ready', 'ready', ''],
    [{port: '/dev/ttyACM0', writable: true, busy: true}, 'In use', 'busy', ''],
    [{port: '/dev/ttyACM0', writable: false}, 'No access', 'urgent', ''],
    [{kind: 'uf2_bootloader', volume: '/run/media/me/RPI-RP2', writable: true}, 'BOOTSEL', 'ready', 'ready for UF2'],
    [{kind: 'uf2_bootloader', volume: null, writable: false}, 'BOOTSEL', 'neutral', 'not mounted'],
    [{kind: 'hid', writable: false}, 'HID', 'neutral', 'no serial port'],
  ];
  for (const [board, badge, tone, detail] of cases) {
    assert.equal(model.statusBadge(board), badge);
    assert.equal(model.statusTone(board), tone, badge);
    assert.equal(model.statusDetail(board), detail, badge);
    // Badge and detail together say what statusText says, without repeating it.
    if (detail) assert.ok(!detail.includes(badge), badge);
  }
});

test('a mounted BOOTSEL volume without write access is urgent, not ready', () => {
  const locked = {kind: 'uf2_bootloader', volume: '/run/media/me/RPI-RP2', writable: false};
  assert.equal(model.statusText(locked), 'BOOTSEL, no write access');
  assert.equal(model.statusDetail(locked), 'no write access');
  assert.equal(model.statusTone(locked), 'urgent');
  assert.equal(model.statusBadge(locked), 'BOOTSEL');
  // Only an explicit writable:false counts: boards from older scans may leave
  // the field out entirely, and a writable volume stays ready.
  const legacy = {kind: 'uf2_bootloader', volume: '/run/media/me/RPI-RP2'};
  const writable = {kind: 'uf2_bootloader', volume: '/run/media/me/RPI-RP2', writable: true};
  for (const board of [legacy, writable]) {
    assert.equal(model.statusText(board), 'BOOTSEL, ready for UF2', board.writable);
    assert.equal(model.statusDetail(board), 'ready for UF2', board.writable);
    assert.equal(model.statusTone(board), 'ready', board.writable);
  }
});

test('row monograms tell boards of one vendor apart', () => {
  assert.equal(model.monogram({friendly_name: 'Arduino Uno'}), 'U');
  assert.equal(model.monogram({friendly_name: 'Arduino Mega 2560'}), 'M');
  assert.equal(model.monogram({friendly_name: 'Raspberry Pi Pico W'}), 'P');
  assert.equal(model.monogram({friendly_name: 'STM32 Nucleo-F401RE'}), 'N');
  assert.equal(model.monogram({friendly_name: 'SparkFun Pro Micro 5V'}), 'P');
  assert.equal(model.monogram({friendly_name: 'ESP32-S2'}), 'E');
  // A label names the board better than its model does.
  assert.equal(model.monogram({friendly_name: 'Arduino Uno', label: 'greenhouse-node'}), 'G');
  // Accents work on device names; a label can only hold [A-Za-z0-9 ._-], so
  // accented names are tested via friendly_name.
  assert.equal(model.monogram({friendly_name: 'ștand'}), 'Ș');
  // A bare vendor name keeps its letter; device strings may lead with symbols.
  assert.equal(model.monogram({friendly_name: 'Arduino'}), 'A');
  assert.equal(model.monogram({product: '** usb2.0-serial'}), 'U');
  assert.equal(model.monogram({}), '•');
});

test('a monogram is one letter or digit, never a symbol or two characters', () => {
  // × (U+00D7) and ÷ (U+00F7) sit inside the accented range but are symbols:
  // the monogram skips to the next letter or digit.
  assert.equal(model.monogram({friendly_name: '×ylophone'}), 'Y');
  assert.equal(model.monogram({friendly_name: '÷8'}), '8');
  // An uppercase that grows to two characters ("ß" uppercases to "SS") still
  // shows one.
  assert.equal(model.monogram({friendly_name: 'ßeta'}), 'S');
});

test('the header line does not repeat the empty board list', () => {
  const scanned = model.parseScan('{"ok":true,"boards":[]}');
  const ready = model.parseDoctor('{"ready":true,"problems":[]}');
  const unready = model.parseDoctor('{"ready":false,"problems":[{"label":"A"}]}');
  assert.equal(model.headerDetail({checked: false, ok: false, boards: []}, 0, ready), 'Scanning for boards…');
  assert.equal(model.headerDetail(model.parseScan(''), 0, ready), 'Board scan failed');
  assert.equal(model.headerDetail(scanned, 0, {checked: false}), 'Checking setup…');
  assert.equal(model.headerDetail(scanned, 0, unready), 'Setup needed');
  assert.equal(model.headerDetail(scanned, 0, ready), 'Ready for a board');
  assert.equal(model.headerDetail(scanned, 1, unready), '1 board connected');
  assert.equal(model.headerDetail(scanned, 3, ready), '3 boards connected');
  for (const [scan, count, doctor] of [[scanned, 0, ready], [scanned, 0, unready], [model.parseScan(''), 0, ready]]) {
    assert.notEqual(model.headerDetail(scan, count, doctor), 'No boards connected');
  }
});

test('the header asks for a logout when only the logout is left', () => {
  const scanned = model.parseScan('{"ok":true,"boards":[]}');
  assert.equal(
    model.headerDetail(scanned, 0, model.parseDoctor('{"ready":false,"pending_relogin":true,"problems":[]}')),
    'Log out to finish setup');
  // Other setup problems still say "Setup needed".
  assert.equal(model.headerDetail(scanned, 0, model.parseDoctor('{"ready":false,"problems":[{"label":"A"}]}')),
    'Setup needed');
});

test('every scan result is marked checked, unlike the panel\'s initial state', () => {
  for (const raw of ['', 'not json', '{"ok":true,"boards":[]}', '{"ok":false,"error":"x"}']) {
    assert.equal(model.parseScan(raw).checked, true, raw);
  }
});

test('setup summary and doctor parsing', () => {
  assert.equal(model.parseDoctor('').checked, false);
  assert.equal(model.parseDoctor('garbage').checked, false);
  const one = model.parseDoctor('{"ready":false,"problems":[{"id":"venv","label":"Create the venv"}]}');
  assert.equal(model.setupSummary(one), 'Create the venv');
  const two = model.parseDoctor('{"ready":false,"problems":[{"id":"a","label":"A"},{"id":"b","label":"B"}]}');
  assert.equal(model.setupSummary(two), '2 setup steps remaining');
  assert.equal(model.setupSummary(model.parseDoctor('{"ready":true,"problems":[]}')), '');
  assert.equal(model.setupSummary(model.parseDoctor('{"ready":false,"pending_relogin":true,"problems":[]}')),
    'Log out and back in to finish setup');
});

test('a failing status script is not reported as a config.toml problem', () => {
  const failed = model.parseStatus('{"ok":false,"config_error":"","error":"/usr/bin/python3 is missing"}');
  assert.equal(failed.configError, '');
  assert.equal(failed.error, '/usr/bin/python3 is missing');
  assert.equal(model.parseStatus('not json').error, 'unparseable status output');
  assert.equal(model.flashText({flash: false}), 'Flashing: disabled in config.toml');
  assert.match(model.flashText({flash: true}), /confirm=true/);
  assert.equal(model.flashText(null), '');
});

test('a failed status check that says nothing is not mistaken for no targets', () => {
  const silent = model.parseStatus('{"ok":false,"config_error":"","error":"","targets":null,"audit":null}');
  assert.equal(silent.ok, false);
  assert.equal(silent.error, 'no details');
  // A healthy check and a config problem keep their own messages.
  assert.equal(model.parseStatus('{"ok":true,"config_error":"","error":""}').error, '');
  const configProblem = model.parseStatus('{"ok":false,"config_error":"config.toml is missing","error":""}');
  assert.equal(configProblem.error, '');
  assert.equal(configProblem.configError, 'config.toml is missing');
});

test('non-object entries in script output are dropped', () => {
  const scan = model.parseScan('{"ok":true,"boards":[null,1,"x",[],{"port":"/dev/ttyACM0"}],"supported_boards":[1]}');
  assert.equal(scan.boards.length, 1);
  assert.equal(scan.supportedBoards[0], '1');
  assert.equal(model.parseDoctor('{"ready":false,"problems":[null,{"label":"A"}]}').problems.length, 1);
});

test('every parser survives random input', () => {
  let seed = 7;
  const rand = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  const alphabet = '{}[]":,.-0123456789 truefalsnokbarsupported_boardserrorproblemsready\\';
  const fixed = ['{"ok":true,"boards":', '{"ready":false,"problems":', '{"ok":true,"targets":', 'null', '[{}]'];
  for (let round = 0; round < 500; round++) {
    let text = rand() < 0.5 ? fixed[Math.floor(rand() * fixed.length)] : '';
    const length = Math.floor(rand() * 80);
    for (let i = 0; i < length; i++) text += alphabet[Math.floor(rand() * alphabet.length)];
    const scan = model.parseScan(text);
    assert.ok(Array.isArray(scan.boards));
    model.visibleBoards(scan.boards, true).forEach((board) => {
      model.shortName(board); model.portName(board); model.statusText(board); model.statusUrgent(board);
      model.statusBadge(board); model.statusTone(board); model.statusDetail(board); model.monogram(board);
      model.boardFacts(board);
    });
    model.trackArrivals({}, scan.boards, round, true, true, 0, 60000);
    model.setupSummary(model.parseDoctor(text));
    model.headerDetail(scan, scan.boards.length, model.parseDoctor(text));
    const status = model.parseStatus(text);
    model.targetRows(status.targets);
    model.auditText(status.audit);
    model.flashText(status.targets);
  }
});

test('a board behind a USB bridge counts once the user identifies it', () => {
  const cp2102 = {port: '/dev/ttyUSB0', vid: '10c4', pid: 'ea60', serial: '0001', board_type: 'unknown'};
  assert.equal(model.visibleBoards([cp2102], true).length, 0);
  for (const extra of [{label: 'greenhouse'}, {chip: 'ESP32'}, {profile_name: 'ESP32-DevKitC'}]) {
    assert.equal(model.visibleBoards([{...cp2102, ...extra}], true).length, 1, JSON.stringify(extra));
    assert.equal(model.identified({...cp2102, ...extra}), true);
  }
  assert.equal(model.visibleBoards([{...cp2102, label: ''}], true).length, 0);
});

test('an identified bridge board is announced on a real plug-in', () => {
  const board = {port: '/dev/ttyUSB0', vid: '10c4', pid: 'ea60', serial: '0001', board_type: 'unknown', label: 'bench'};
  let state = model.trackArrivals({}, [], 1000, false, true);
  state = model.trackArrivals(state.seen, [board], 6000, false, true);
  assert.equal(JSON.stringify(state.arrived.map((b) => b.port)), '["/dev/ttyUSB0"]');
});

test('labelling a board that is already plugged in does not announce it', () => {
  const plain = {port: '/dev/ttyUSB0', vid: '1a86', pid: '7523', serial: '', board_type: 'unknown'};
  let state = model.trackArrivals({}, [plain], 1000, false, false);
  state = model.trackArrivals(state.seen, [{...plain, label: 'nano'}], 6000, false, true);
  assert.equal(state.arrived.length, 0);
});

test('settings typed into shell.json parse safely', () => {
  assert.equal(model.intSetting('10', 5, 2, 60), 10);
  assert.equal(model.intSetting('fast', 5, 2, 60), 5);
  assert.equal(model.intSetting(undefined, 5, 2, 60), 5);
  assert.equal(model.intSetting(500, 5, 2, 60), 60);
  assert.equal(model.intSetting(0, 5, 2, 60), 2);
  assert.equal(model.boolSetting('true', false), true);
  assert.equal(model.boolSetting('false', true), false);
  assert.equal(model.boolSetting('yes', true), true);
  assert.equal(model.boolSetting(false, true), false);
});
