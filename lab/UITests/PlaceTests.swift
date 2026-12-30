import XCTest

/// Where the first button is on other iPhones, and how much of the page the phone's own list
/// leaves to see.
final class PlaceTests: XCTestCase {
  let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")

  func pause(_ seconds: Double) {
    RunLoop.current.run(until: Date(timeIntervalSinceNow: seconds))
  }

  func note(_ text: String) {
    print("LAB \(text)")
  }

  func test5Place() {
    continueAfterFailure = true
    XCUIDevice.shared.system.open(URL(string: "http://localhost:8123/")!)
    _ = safari.wait(for: .runningForeground, timeout: 30)
    pause(8)
    let screen = safari.frame
    note("SCREEN \(Int(screen.width))x\(Int(screen.height))")
    for text in safari.webViews.staticTexts.allElementsBoundByIndex.map(\.label) where text.contains("screen") {
      note("PAGE \(text.replacingOccurrences(of: "\n", with: " ").prefix(400))")
    }
    for name in ["MoreMenuButton", "PageFormatMenuButton", "ShareButton", "BackButton", "TabOverviewButton"] {
      let button = safari.buttons[name].firstMatch
      if button.exists {
        note("PLACE \(name) '\(button.label)' \(button.frame), middle \(Int(button.frame.midX)) from the left, \(Int(screen.width - button.frame.midX)) from the right, \(Int(screen.height - button.frame.midY)) from the bottom")
      }
    }
    for turn in 0..<4 where !safari.buttons["ShareButton"].exists {
      let menu = safari.buttons["MoreMenuButton"].firstMatch
      if turn % 2 == 0 { menu.tap() } else { menu.press(forDuration: 0.15) }
      pause(2.5)
    }
    guard safari.buttons["ShareButton"].exists else {
      note("NO SHARE")
      return
    }
    note("SHARE at \(safari.buttons["ShareButton"].frame)")
    safari.buttons["ShareButton"].tap()
    pause(5)
    note("LIST \(safari.otherElements["ActivityListView"].firstMatch.frame)")
    for cell in safari.cells.matching(identifier: "actionGroupCell").allElementsBoundByIndex {
      note("CELL '\(cell.label)' \(cell.frame)")
    }
  }
}
