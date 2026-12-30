import XCTest

/// Walks the way to the app on a simulated iPhone, from the link to the notifications. It
/// taps only what the page says to tap, by the names that the page gives, and writes down
/// what is on the screen after every step: the name of everything and where it is.
final class LabTests: XCTestCase {
  static let out = ProcessInfo.processInfo.environment["LAB_OUT"] ?? "/tmp/lab"
  static let site = "https://\(ProcessInfo.processInfo.environment["LAB_HOST"] ?? "localhost"):8443"
  static var steps = 0
  let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
  let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
  let webapp = XCUIApplication(bundleIdentifier: "com.apple.webapp")

  override func setUp() {
    continueAfterFailure = true
  }

  func pause(_ seconds: Double) {
    RunLoop.current.run(until: Date(timeIntervalSinceNow: seconds))
  }

  func note(_ text: String) {
    print("LAB \(text)")
  }

  /// Every named thing on the screen, with its frame. brief: only what somebody can tap or read.
  func tell(_ name: String, _ app: XCUIApplication) {
    Self.steps += 1
    note("---- \(name) (\(Int(Date().timeIntervalSince1970) % 10000))")
    // The picture after the names: by then the page has been painted too.
    defer {
      try? XCUIScreen.main.screenshot().pngRepresentation
        .write(to: URL(fileURLWithPath: String(format: "%@/%02d-%@.png", Self.out, Self.steps, name)))
    }
    let pattern = #"^\s*→?\s*([A-Za-z ()]+), 0x[0-9a-f]+, (?:pid: \d+, )?\{\{([-\d.]+), ([-\d.]+)\}, \{([-\d.]+), ([-\d.]+)\}\}(.*)$"#
    guard let regex = try? NSRegularExpression(pattern: pattern) else { return }
    let telling = ["Button", "Cell", "StaticText", "Link", "Icon", "Alert", "NavigationBar", "TextField", "Switch", "WebView", "Dialog", "Sheet"]
    var before = ""
    for line in app.debugDescription.split(separator: "\n").map(String.init) {
      guard let m = regex.firstMatch(in: line, range: NSRange(line.startIndex..., in: line)) else { continue }
      let part = { (i: Int) in String(line[Range(m.range(at: i), in: line)!]) }
      let (x, y, w, h) = (Double(part(2))!, Double(part(3))!, Double(part(4))!, Double(part(5))!)
      let (kind, rest) = (part(1).trimmingCharacters(in: .whitespaces), part(6))
      let list = rest.contains("ActivityListView") || rest.contains("activityCollectionView")
      if !list && !telling.contains(kind) { continue }
      if w < 1 || h < 1 || y > 960 || y + h < 0 || !rest.contains(": '") { continue }
      let said = "\(kind) [\(Int(x)),\(Int(y)) \(Int(w))x\(Int(h))]\(rest.prefix(150))"
      if said != before { note("  " + said) }
      before = said
    }
  }

  func find(_ app: XCUIApplication, _ labels: String...) -> XCUIElement? {
    for label in labels {
      let match = NSPredicate(format: "label ==[c] %@ OR identifier == %@", label, label)
      let found = app.descendants(matching: .any).matching(match).firstMatch
      if found.exists { return found }
    }
    return nil
  }

  /// A button or a line of a list of the phone itself, not the one that the page draws.
  func real(_ app: XCUIApplication, _ name: String) -> XCUIElement? {
    let match = NSPredicate(format: "label ==[c] %@ OR identifier == %@", name, name)
    for kind in [app.buttons, app.cells] {
      let found = kind.matching(match).firstMatch
      if found.exists && found.frame.width > 0 { return found }
    }
    return nil
  }

  func wait(_ seconds: Double, _ what: () -> Bool) -> Bool {
    let end = Date(timeIntervalSinceNow: seconds)
    while Date() < end {
      if what() { return true }
      pause(0.7)
    }
    return what()
  }

  /// The same button by its place, for when the page has its name wrong.
  func byPlace(_ step: Int) -> XCUIElement? {
    let cells = safari.cells.matching(identifier: "actionGroupCell").allElementsBoundByIndex
    switch step {
    case 0: return real(safari, "ShareButton")
    case 1: return cells.filter { $0.frame.width < 120 && $0.frame.maxX <= safari.frame.width }.max { $0.frame.midX < $1.frame.midX }
    case 2: return cells.first { $0.label.contains("Αφετηρ") || $0.label.contains("αφετηρ") || $0.label.contains("Home Screen") }
    default:
      let bar = safari.navigationBars.firstMatch
      return bar.exists ? bar.buttons.allElementsBoundByIndex.max { $0.frame.midX < $1.frame.midX } : nil
    }
  }

  func tapReal(_ step: Int, _ name: String) -> Bool {
    if wait(8, { real(safari, name) != nil }), let found = real(safari, name) {
      note("RIGHT NAME '\(name)' at \(found.frame)")
      found.tap()
    } else if let found = byPlace(step) {
      note("WRONG NAME '\(name)': it is '\(found.label)' at \(found.frame)")
      found.tap()
    } else {
      note("WRONG NAME '\(name)' is nowhere")
      return false
    }
    pause(3)
    return true
  }

  func icon() -> XCUIElement {
    springboard.icons.matching(NSPredicate(format: "label BEGINSWITH 'Poures'")).firstMatch
  }

  func signIn(_ app: XCUIApplication) {
    pause(3)
    // The form of the local site stands in for Google.
    for turn in 1...3 {
      find(app, "Συνέχεια με Google")?.tap()
      if wait(12, { app.webViews.buttons["Sign in"].exists }) {
        note("FORM after tap \(turn)")
        app.webViews.buttons["Sign in"].tap()
        pause(3)
        return
      }
      note("NO FORM to sign in after tap \(turn)")
      tell("no-form-\(turn)", app)
    }
  }

  /// The words of the page from the top down, all of them from the same moment.
  func words(_ app: XCUIApplication) -> [String] {
    var found: [(label: String, top: Double)] = []
    func look(_ one: any XCUIElementSnapshot) {
      if one.elementType == .staticText { found.append((one.label, Double(one.frame.minY))) }
      one.children.forEach(look)
    }
    for turn in 1...3 {
      if let page = try? app.webViews.firstMatch.snapshot() {
        look(page)
        break
      }
      note("no snapshot, turn \(turn)")
      pause(2)
    }
    return found.filter { !$0.label.isEmpty && Int($0.label) == nil }.sorted { $0.top < $1.top }.map(\.label)
  }

  func test3Real() {
    XCUIDevice.shared.system.open(URL(string: Self.site + "/app/")!)
    _ = safari.wait(for: .runningForeground, timeout: 30)
    note("SIGN-IN PAGE \(wait(40) { find(safari, "Χωρίς είσοδο") != nil })")
    tell("signin", safari)
    signIn(safari)
    note("STEPS PAGE \(wait(40) { find(safari, "Πάτα με τη σειρά") != nil })")
    pause(1)
    tell("steps", safari)

    // What the page says to tap.
    let words = words(safari)
    note("WORDS \(words)")
    if let trouble = words.first(where: { $0.contains("reloaded") }) { note("TROUBLE \(trouble)") }
    let others = ["Κλείσιμο", "Πάτα με τη σειρά", "πάνω δεξιά"]
    let names = Array(words.filter { !others.contains($0) && !$0.hasPrefix("Μετά") && !$0.hasPrefix("Ξεκίνα") && !$0.contains("reloaded") }.prefix(4))
    note("NAMES \(names)")

    guard let menu = real(safari, "MoreMenuButton") else {
      note("NO MENU BUTTON")
      return
    }
    note("MENU BUTTON at \(menu.frame), its middle is \(menu.frame.midX) from the left and \(safari.frame.width - menu.frame.midX) from the right")
    for turn in 0..<4 where real(safari, "ShareButton") == nil {
      note("open the menu, turn \(turn)")
      if turn % 2 == 0 { menu.tap() } else { menu.press(forDuration: 0.15) }
      pause(2.5)
    }
    tell("menu", safari)
    for (n, name) in names.enumerated() {
      guard tapReal(n, name) else {
        tell("lost-\(n)", safari)
        break
      }
      if n < 3 { tell("after-\(n)", safari) }
    }
    pause(2)
    note("AFTER ADD safari \(safari.state.rawValue), springboard \(springboard.state.rawValue)")
    tell("home", springboard)
    if !icon().exists {
      XCUIDevice.shared.press(.home)
      pause(2)
    }
    for _ in 0..<3 where !(icon().exists && icon().isHittable) {
      springboard.swipeLeft()
      pause(1.5)
    }
    guard icon().exists else {
      note("NO ICON")
      tell("no-icon", springboard)
      return
    }
    note("ICON '\(icon().label)'")
    icon().tap()
    inTheApp()

    // Once more from the icon: does it ask again, is somebody still in?
    webapp.terminate()
    pause(2)
    icon().tap()
    pause(12)
    note("AGAIN last step \(find(webapp, "Ένα τελευταίο") != nil), sign in \(find(webapp, "Μπες μια φορά κι εδώ") != nil)")
    tell("again", webapp)

    // The way out of another app: does the system still know this kind of link?
    XCUIDevice.shared.press(.home)
    pause(2)
    XCUIDevice.shared.system.open(URL(string: "x-safari-" + Self.site + "/rules/")!)
    note("X-SAFARI opens Safari: \(safari.wait(for: .runningForeground, timeout: 10))")
    pause(5)
  }

  func asks() -> String {
    find(webapp, "Ένα τελευταίο") != nil ? "notifications" : find(webapp, "Μπες μια φορά κι εδώ") != nil ? "sign-in" : ""
  }

  func inTheApp() {
    _ = webapp.wait(for: .runningForeground, timeout: 20)
    _ = wait(40) { asks() != "" }
    note("THE APP ASKS FOR \(asks())")
    tell("app", webapp)
    if asks() == "sign-in" {
      signIn(webapp)
      _ = wait(30) { asks() == "notifications" }
      note("AFTER THE SIGN-IN IT ASKS FOR \(asks())")
      tell("app-in", webapp)
    }
    guard let button = find(webapp, "Άνοιξε τις ειδοποιήσεις") else {
      note("NO BUTTON for the notifications")
      return
    }
    button.tap()
    let alert = springboard.alerts.firstMatch
    if alert.waitForExistence(timeout: 12) {
      note("ALERT \(alert.label) | \(alert.buttons.allElementsBoundByIndex.map(\.label))")
      tell("alert", springboard)
      alert.buttons.element(boundBy: alert.buttons.count - 1).tap()
    } else {
      note("NO ALERT")
    }
    pause(1)
    tell("allowed", webapp)
    pause(5)
    tell("allowed-later", webapp)
    tell("banner", springboard)
  }
}
