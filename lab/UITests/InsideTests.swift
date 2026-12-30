import XCTest

/// A link that is opened inside another app, with the browser that iOS lends to it and with a
/// plain view, and Safari in its other two layouts: what the page can know and where Share is.
final class InsideTests: XCTestCase {
  let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")

  func pause(_ seconds: Double) {
    RunLoop.current.run(until: Date(timeIntervalSinceNow: seconds))
  }

  func note(_ text: String) {
    print("LAB \(text)")
  }

  /// All the buttons and the rows of the phone itself, from one moment.
  func buttons(_ app: XCUIApplication) {
    func look(_ one: any XCUIElementSnapshot) {
      if [.button, .cell, .switch].contains(one.elementType) && one.frame.width > 0 {
        note("  '\(one.identifier)' '\(one.label)' [\(Int(one.frame.minX)),\(Int(one.frame.minY)) \(Int(one.frame.width))x\(Int(one.frame.height))]")
      }
      one.children.forEach(look)
    }
    if let all = try? app.snapshot() { look(all) } else { note("no snapshot") }
  }

  func share(_ app: XCUIApplication) {
    let share = app.descendants(matching: .any).matching(NSPredicate(format: "identifier == 'ShareButton'")).firstMatch
    note("SHARE exists \(share.exists), at \(share.exists ? share.frame : .zero)")
    guard share.exists else { return }
    share.tap()
    pause(5)
    let more = app.cells.matching(NSPredicate(format: "label ==[c] 'View More'")).firstMatch
    note("VIEW MORE \(more.exists)")
    if more.exists {
      more.tap()
      pause(4)
    }
    note("ADD TO HOME SCREEN \(app.cells.matching(NSPredicate(format: "label ==[c] 'Add to Home Screen'")).count)")
  }

  func test6Inside() {
    continueAfterFailure = true
    let app = XCUIApplication()
    app.launch()
    pause(12)
    note("---- lent, screen \(app.frame)")
    buttons(app)
    share(app)

    app.terminate()
    app.launchEnvironment = ["LAB_KIND": "plain", "LAB_LINK": "http://localhost:8123/?plain=1"]
    app.launch()
    pause(10)
    note("---- plain")
    buttons(app)
    app.terminate()
  }

  func test7Layouts() {
    continueAfterFailure = true
    let settings = XCUIApplication(bundleIdentifier: "com.apple.Preferences")
    for layout in ["Bottom", "Top"] {
      settings.terminate()
      settings.launch()
      pause(4)
      for name in ["Apps", "Safari"] {
        let row = settings.descendants(matching: .any).matching(NSPredicate(format: "label == %@ AND elementType IN {9, 75, 48}", name)).firstMatch
        for _ in 0..<8 where !(row.exists && row.isHittable) {
          settings.swipeUp()
          pause(1)
        }
        guard row.exists else {
          note("NO ROW \(name)")
          buttons(settings)
          return
        }
        row.tap()
        pause(3)
      }
      let choice = settings.descendants(matching: .any).matching(NSPredicate(format: "label == %@", layout)).firstMatch
      for _ in 0..<8 where !(choice.exists && choice.isHittable) {
        settings.swipeUp()
        pause(1)
      }
      note("LAYOUT \(layout) \(choice.exists)")
      guard choice.exists else {
        buttons(settings)
        return
      }
      choice.tap()
      pause(2)
      safari.terminate()
      XCUIDevice.shared.system.open(URL(string: "http://localhost:8123/?layout=\(layout)")!)
      _ = safari.wait(for: .runningForeground, timeout: 30)
      pause(8)
      note("---- \(layout)")
      buttons(safari)
      share(safari)
    }
  }
}
