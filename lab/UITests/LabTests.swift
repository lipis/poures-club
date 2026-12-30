import XCTest

/// Drives Safari on a simulated iPhone the way a thumb would, and writes down what
/// is on the screen after every step: the name of everything and where it is.
final class LabTests: XCTestCase {
  static let out = ProcessInfo.processInfo.environment["LAB_OUT"] ?? "/tmp/lab"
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

  /// Every named thing on the screen, with its frame.
  func tell(_ name: String, _ app: XCUIApplication) {
    Self.steps += 1
    try? XCUIScreen.main.screenshot().pngRepresentation
      .write(to: URL(fileURLWithPath: String(format: "%@/%02d-%@.png", Self.out, Self.steps, name)))
    note("---- \(name) (\(Int(Date().timeIntervalSince1970) % 10000))")
    let pattern = #"^\s*→?\s*([A-Za-z ()]+), 0x[0-9a-f]+, (?:pid: \d+, )?\{\{([-\d.]+), ([-\d.]+)\}, \{([-\d.]+), ([-\d.]+)\}\}(.*)$"#
    guard let regex = try? NSRegularExpression(pattern: pattern) else { return }
    var before = ""
    for line in app.debugDescription.split(separator: "\n").map(String.init) {
      guard let m = regex.firstMatch(in: line, range: NSRange(line.startIndex..., in: line)) else { continue }
      let part = { (i: Int) in String(line[Range(m.range(at: i), in: line)!]) }
      let (x, y, w, h) = (Double(part(2))!, Double(part(3))!, Double(part(4))!, Double(part(5))!)
      let rest = part(6)
      if w < 1 || h < 1 || y > 960 || y + h < 0 || !rest.contains(": '") { continue }
      let said = "\(part(1)) [\(Int(x)),\(Int(y)) \(Int(w))x\(Int(h))]\(rest.prefix(150))"
      if said != before { note("  " + said) }
      before = said
    }
  }

  func find(_ app: XCUIApplication, _ labels: [String]) -> XCUIElement? {
    for label in labels {
      let match = NSPredicate(format: "label ==[c] %@ OR identifier == %@", label, label)
      let found = app.descendants(matching: .any).matching(match).firstMatch
      if found.exists { return found }
    }
    return nil
  }

  @discardableResult
  func tap(_ app: XCUIApplication, _ labels: String..., wait: Double = 1.5) -> Bool {
    guard let found = find(app, labels) else {
      note("MISSING \(labels)")
      return false
    }
    note("tap '\(found.label)' at \(found.frame)")
    found.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
    pause(wait)
    return true
  }

  func seen(_ app: XCUIApplication, _ label: String) -> Bool {
    if let found = find(app, [label]) {
      note("SEEN \(label) at \(found.frame) hittable=\(found.isHittable)")
      return true
    }
    note("NOT SEEN \(label)")
    return false
  }

  func openPage(_ what: String) {
    let url = URL(string: "http://localhost:8123/?\(what)=\(Int(Date().timeIntervalSince1970))")!
    XCUIDevice.shared.system.open(url)
    _ = safari.wait(for: .runningForeground, timeout: 30)
    for _ in 0..<10 where find(safari, ["Share address"]) == nil { pause(1.5) }
    pause(1)
  }

  func pullUp(_ app: XCUIApplication) {
    let from = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.85))
    let to = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.25))
    from.press(forDuration: 0.05, thenDragTo: to)
    pause(1.5)
  }

  /// The button on the page opens the share sheet of the system: is it there?
  func test1Page() {
    for name in ["Share address", "Share title and address"] {
      openPage("own")
      note("== \(name)")
      tell("page", safari)
      guard tap(safari, name, wait: 4) else { continue }
      tell("own-sheet", safari)
      if !seen(safari, "Add to Home Screen") {
        pullUp(safari)
        tell("own-sheet-up", safari)
        if !seen(safari, "Add to Home Screen") {
          pullUp(safari)
          tell("own-sheet-end", safari)
          note("ANSWER \(name): \(seen(safari, "Add to Home Screen") ? "yes" : "no")")
        } else {
          note("ANSWER \(name): yes, after a pull")
        }
      } else {
        note("ANSWER \(name): yes, at once")
      }
      safari.terminate()
      pause(2)
    }
  }

  /// The way of Safari itself, up to the icon, and then the app.
  func test2Safari() {
    openPage("way")
    tell("page", safari)
    if find(safari, ["ShareButton"]) == nil {
      tap(safari, "MoreMenuButton", "More", "PageFormatMenuButton", "Page Menu", wait: 2.5)
      tell("menu", safari)
    }
    tap(safari, "ShareButton", "Share", "Share…", wait: 4)
    tell("share", safari)
    if !seen(safari, "Add to Home Screen") {
      tap(safari, "View More", "More Actions", wait: 2)
      if !seen(safari, "Add to Home Screen") {
        pullUp(safari)
      }
      tell("share-up", safari)
    }
    tap(safari, "Add to Home Screen", wait: 4)
    tell("add", safari)
    tap(safari, "Add", wait: 4)
    note("after Add: safari \(safari.state.rawValue), springboard \(springboard.state.rawValue)")
    tell("added-safari", safari)
    XCUIDevice.shared.press(.home)
    pause(3)
    tell("home", springboard)
    for _ in 0..<3 where find(springboard, ["Lab", "Poures Lab"])?.isHittable != true {
      springboard.swipeLeft()
      pause(1.5)
      tell("home-next", springboard)
    }
    tap(springboard, "Lab", "Poures Lab", wait: 7)
    note("app: \(webapp.state.rawValue)")
    tell("app", webapp)
    tap(webapp, "Ask for notifications", wait: 3)
    tell("app-ask", springboard)
    tap(springboard, "Allow", wait: 3)
    tell("app-allowed", webapp)
  }
}
