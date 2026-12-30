import XCTest

/// Drives Safari on a simulated iPhone the way a thumb would, and keeps a picture
/// and the names of everything on the screen after every step.
final class LabTests: XCTestCase {
  static let out = ProcessInfo.processInfo.environment["LAB_OUT"] ?? "/tmp/lab"
  static var steps = 0
  let page = URL(string: "http://localhost:8123/")!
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
    let path = Self.out + "/steps.log"
    let line = text + "\n"
    if let file = FileHandle(forWritingAtPath: path) {
      file.seekToEndOfFile()
      file.write(line.data(using: .utf8)!)
      file.closeFile()
    } else {
      try? line.write(toFile: path, atomically: true, encoding: .utf8)
    }
  }

  func shot(_ name: String, _ apps: XCUIApplication...) {
    Self.steps += 1
    let base = String(format: "%@/%02d-%@", Self.out, Self.steps, name)
    try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: base + ".png"))
    for (i, app) in apps.enumerated() {
      let path = base + (i == 0 ? "" : "-\(i)") + ".txt"
      try? app.debugDescription.write(toFile: path, atomically: true, encoding: .utf8)
    }
    note("shot \(base)")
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
    note("tap \(found.label) at \(found.frame)")
    found.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
    pause(wait)
    return true
  }

  func seen(_ app: XCUIApplication, _ label: String) {
    if let found = find(app, [label]) {
      note("SEEN \(label) at \(found.frame) hittable=\(found.isHittable)")
    } else {
      note("NOT SEEN \(label)")
    }
  }

  func openPage(_ url: URL) {
    XCUIDevice.shared.system.open(url)
    _ = safari.wait(for: .runningForeground, timeout: 30)
    pause(4)
  }

  func pullUp(_ app: XCUIApplication) {
    let from = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.85))
    let to = app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.25))
    from.press(forDuration: 0.05, thenDragTo: to)
    pause(1.5)
  }

  /// The button on the page opens the share sheet of the system: is it there?
  func test1Page() {
    openPage(page)
    shot("page", safari)
    for name in ["Share address", "Share title and address"] {
      note("== \(name)")
      tap(safari, name, wait: 3)
      shot("sheet", safari)
      seen(safari, "Add to Home Screen")
      pullUp(safari)
      shot("sheet-up", safari)
      seen(safari, "Add to Home Screen")
      if tap(safari, "View More", "More Actions") {
        shot("sheet-more", safari)
        seen(safari, "Add to Home Screen")
      }
      pullUp(safari)
      shot("sheet-end", safari)
      seen(safari, "Add to Home Screen")
      if !tap(safari, "Close", "Done", "header.closeButton") {
        safari.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.05)).tap()
      }
      pause(2)
      shot("closed", safari)
    }
  }

  /// The way of Safari itself, up to the icon.
  func test2Safari() {
    openPage(page)
    shot("page", safari)
    if find(safari, ["Share", "ShareButton"]) == nil {
      tap(safari, "MoreMenuButton", "More", "PageFormatMenuButton", "Page Menu")
      shot("menu", safari)
    }
    tap(safari, "ShareButton", "Share", wait: 3)
    shot("share", safari)
    seen(safari, "Add to Home Screen")
    pullUp(safari)
    shot("share-up", safari)
    seen(safari, "Add to Home Screen")
    if find(safari, ["Add to Home Screen"]) == nil {
      tap(safari, "View More", "More Actions")
      shot("share-more", safari)
    }
    tap(safari, "Add to Home Screen", wait: 3)
    shot("add", safari, springboard)
    tap(safari, "Add", wait: 3)
    shot("added", safari, springboard)
    XCUIDevice.shared.press(.home)
    pause(2)
    shot("home", springboard)
  }

  func test3App() {
    XCUIDevice.shared.press(.home)
    pause(1)
    for _ in 0..<4 where !(find(springboard, ["Lab"])?.isHittable ?? false) {
      springboard.swipeLeft()
      pause(1)
    }
    shot("home", springboard)
    tap(springboard, "Lab", wait: 6)
    shot("app", webapp, springboard)
    tap(webapp, "Ask for notifications", wait: 3)
    shot("app-ask", webapp, springboard)
    tap(springboard, "Allow", wait: 2)
    shot("app-allowed", webapp, springboard)
  }
}
