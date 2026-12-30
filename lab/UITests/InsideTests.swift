import XCTest

/// A link that is opened inside another app with the browser that iOS lends to it: what the
/// page can know, where the buttons are and whether Add to Home Screen is there.
final class InsideTests: XCTestCase {
  func pause(_ seconds: Double) {
    RunLoop.current.run(until: Date(timeIntervalSinceNow: seconds))
  }

  func note(_ text: String) {
    print("LAB \(text)")
  }

  func buttons(_ app: XCUIApplication) {
    for button in app.buttons.allElementsBoundByIndex where button.exists && button.frame.width > 0 {
      note("BUTTON '\(button.identifier)' '\(button.label)' \(button.frame)")
    }
    for cell in app.cells.allElementsBoundByIndex where cell.exists && cell.frame.width > 0 {
      note("CELL '\(cell.identifier)' '\(cell.label)' \(cell.frame)")
    }
  }

  func test6Inside() {
    continueAfterFailure = true
    let app = XCUIApplication()
    app.launch()
    pause(12)
    note("---- inside, screen \(app.frame)")
    note("VIEW \(app.webViews.firstMatch.frame)")
    buttons(app)
    let words = NSPredicate(format: "identifier == 'ShareButton' OR label ==[c] 'Share' OR identifier == 'MoreMenuButton'")
    let share = app.buttons.matching(words)
    note("SHARE BUTTONS \(share.count)")
    guard share.count > 0 else { return }
    share.element(boundBy: 0).tap()
    pause(5)
    note("---- after the first of them")
    buttons(app)
    let behind = app.buttons.matching(NSPredicate(format: "label ==[c] 'Share'"))
    if app.cells.count == 0 && behind.count > 0 {
      behind.element(boundBy: behind.count - 1).tap()
      pause(5)
      note("---- after Share")
      buttons(app)
    }
    let more = app.cells.matching(NSPredicate(format: "label ==[c] 'View More' OR label ==[c] 'More'"))
    if more.count > 0 {
      more.element(boundBy: more.count - 1).tap()
      pause(4)
      note("---- after View More")
      buttons(app)
    }
    let add = app.cells.matching(NSPredicate(format: "label CONTAINS[c] 'Home Screen'"))
    note("ADD TO HOME SCREEN \(add.count)")
  }
}
