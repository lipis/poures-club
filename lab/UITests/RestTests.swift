import XCTest

/// What the walk left open: whether the first tap on the sign-in is ever lost, and the end of
/// the way, from the icon to the notifications.
final class RestTests: LabTests {
  /// A part of a name is enough: the icon in a button is a letter of its own.
  func part(_ app: XCUIApplication, _ text: String) -> XCUIElement? {
    let match = NSPredicate(format: "label CONTAINS %@", text)
    for kind in [app.buttons, app.links, app.cells] {
      let found = kind.matching(match).firstMatch
      if found.exists && found.frame.width > 0 { return found }
    }
    return nil
  }

  func form(_ app: XCUIApplication) -> Bool { app.webViews.buttons["Sign in"].exists }

  func test8Taps() {
    for turn in 1...6 {
      XCUIDevice.shared.system.open(URL(string: Self.site + "/app/?turn=\(turn)")!)
      _ = safari.wait(for: .runningForeground, timeout: 30)
      _ = wait(40) { part(safari, "Συνέχεια με Google") != nil && !form(safari) }
      pause(turn.isMultiple(of: 2) ? 1 : 4)
      if turn == 1 { print(safari.debugDescription.split(separator: "\n").filter { !$0.contains("Other, 0x") }.prefix(70).map { "LAB RAW \($0.prefix(200))" }.joined(separator: "\n")) }
      for tap in 1...3 {
        guard let button = part(safari, "Συνέχεια με Google") else {
          note("TURN \(turn) no button")
          break
        }
        note("TURN \(turn) tap \(tap) at \(button.frame), hittable \(button.isHittable)")
        button.tap()
        let came = wait(8) { form(safari) }
        note("TURN \(turn) tap \(tap) form \(came)")
        if came { break }
      }
    }
  }

  /// Add is grey until the phone has read the page once more, and a tap on it does nothing.
  func patient(_ name: String) -> Bool {
    let ready = { [self] () -> Bool in real(safari, name)?.isEnabled ?? false }
    guard wait(60, ready), let found = real(safari, name) else {
      note("NOWHERE '\(name)', there \(real(safari, name) != nil), enabled \(real(safari, name)?.isEnabled ?? false)")
      tell("nowhere", safari)
      return false
    }
    note("TAP '\(name)'")
    found.tap()
    pause(2)
    for turn in 2...4 where name == "Add" && safari.state == .runningForeground && ready() {
      note("TAP '\(name)', turn \(turn)")
      real(safari, name)?.tap()
      pause(4)
    }
    return true
  }

  /// The same button again, now that the phone has said yes.
  func more(_ times: Int) {
    for turn in 1...times {
      guard let button = part(webapp, "Άνοιξε τις ειδοποιήσεις") else { return note("MORE \(turn): the button has gone") }
      button.tap()
      let done = wait(8) { find(webapp, "Έτοιμο!") != nil }
      note("MORE \(turn): ready \(done), says that it failed \(find(webapp, "Δεν έγινε. Δοκίμασε ξανά.") != nil)")
    }
  }

  func test9End() {
    XCUIDevice.shared.system.open(URL(string: Self.site + "/app/")!)
    _ = safari.wait(for: .runningForeground, timeout: 30)
    for _ in 1...4 {
      _ = wait(30) { part(safari, "Συνέχεια με Google") != nil }
      pause(2)
      part(safari, "Συνέχεια με Google")?.tap()
      if wait(12, { form(safari) }) { break }
    }
    safari.webViews.buttons["Sign in"].tap()
    note("STEPS \(wait(40) { find(safari, "Πάτα με τη σειρά") != nil })")
    pause(2)
    // The page that the app opens with, in Safari first: does this iOS get through it?
    XCUIDevice.shared.system.open(URL(string: Self.site + "/")!)
    let began = Date()
    let there = wait(40) { find(safari, "Πάτα με τη σειρά") == nil && safari.webViews.links.count > 8 }
    note("HOMEPAGE in Safari \(there) after \(Int(Date().timeIntervalSince(began)))s, links \(safari.webViews.links.count)")
    tell("homepage", safari)
    XCUIDevice.shared.system.open(URL(string: Self.site + "/app/")!)
    note("STEPS AGAIN \(wait(40) { find(safari, "Πάτα με τη σειρά") != nil })")
    pause(2)
    for turn in 0..<4 where real(safari, "ShareButton") == nil {
      if turn % 2 == 0 { real(safari, "MoreMenuButton")?.tap() } else { real(safari, "MoreMenuButton")?.press(forDuration: 0.15) }
      pause(3)
    }
    // Before iOS 26 Share is in sight, and there is no View More.
    let old = real(safari, "MoreMenuButton") == nil
    if old {
      tell("bar", safari)
      let words = words(safari)
      note("WORDS \(words)")
      if let share = real(safari, "ShareButton") { note("SHARE at \(share.frame), its middle is \(share.frame.midX) from the left of \(safari.frame.width)") }
      real(safari, "ShareButton")?.tap()
      _ = wait(45) { real(safari, "Add to Home Screen") != nil || safari.cells.count > 6 }
      pause(2)
      tell("list", safari)
      for turn in 1...6 where !(real(safari, "Add to Home Screen")?.isHittable ?? false) {
        note("not in sight yet, swipe \(turn)")
        safari.swipeUp()
        pause(1.5)
      }
    }
    for name in old ? ["Add to Home Screen", "Add"] : ["Share", "View More", "Add to Home Screen", "Add"] where !patient(name) { return }
    // The phone goes to its Home Screen by itself once it is there.
    note("ICON \(wait(45) { icon().exists }), springboard \(springboard.state.rawValue)")
    pause(3)
    for turn in 0..<5 where !(icon().exists && icon().isHittable) {
      if turn == 0 { XCUIDevice.shared.press(.home) } else { springboard.swipeLeft() }
      pause(2)
    }
    if !icon().exists { tell("no-icon", springboard) }
    icon().tap()
    _ = webapp.wait(for: .runningForeground, timeout: 30)
    _ = wait(60) { asks() != "" }
    note("THE APP ASKS FOR \(asks())")
    tell("last", webapp)
    guard let button = part(webapp, "Άνοιξε τις ειδοποιήσεις") else {
      note("NO BUTTON for the notifications")
      return
    }
    button.tap()
    // It may ask in the app's own window or over it.
    var alert: XCUIElement?
    _ = wait(15) {
      alert = [springboard, webapp].map(\.alerts.firstMatch).first(where: \.exists)
      return alert != nil
    }
    if let alert {
      note("ALERT \(alert.label) | \(alert.staticTexts.allElementsBoundByIndex.map(\.label)) | \(alert.buttons.allElementsBoundByIndex.map(\.label))")
      tell("alert", springboard)
      alert.buttons["Allow"].tap()
      note("ALLOWED")
    } else {
      note("NO ALERT")
    }
    for second in [1, 2, 3, 6] {
      pause(1)
      note("AFTER \(second)s ready \(find(webapp, "Έτοιμο!") != nil), still asks \(asks())")
      if second == 1 { tell("ready", webapp) }
    }
    pause(4)
    more(2)
    webapp.terminate()
    pause(2)
    icon().tap()
    _ = webapp.wait(for: .runningForeground, timeout: 30)
    _ = wait(20) { asks() != "" }
    note("AGAIN it asks for '\(asks())'")
    tell("again", webapp)
    more(2)
  }
}
