from playwright.sync_api import sync_playwright
import time
import re

def extract_assignments():
    USER_DATA_DIR = "./playwright_session"
    
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False, 
            args=["--disable-blink-features=AutomationControlled"]
        )
        page = browser.pages[0]

        print("[System] Navigating to Teams...")
        page.goto("https://teams.microsoft.com/v2/", timeout=60000)

        try:
            # 1. Open the Assignments App
            page.get_by_text("Assignments", exact=True).first.click()
            print("[System] Clicked Assignments tab in main UI...")
        except Exception as e:
            print(f"[Error] Navigation failed: {e}")
            browser.close()
            return
            
        print("[System] Waiting for Microsoft's micro-frontend to mount...")
        time.sleep(5) # Buffer for iframe network load
        
        # 2. Lock onto the Assignments Micro-Frontend (Iframe)
        # We use a regex match on the URL you discovered in the diagnostic phase
        assignment_frame = page.frame_locator(f"iframe[src*='assignments.edu.cloud.microsoft']")
        
        if not assignment_frame:
            print("[Fatal] Could not lock onto the assignments iframe. Exiting.")
            browser.close()
            return

        print("[System] Locked onto Assignments Frame. Scanning UI state...")

        try:
            # 3. Handle the "Past Due" Lazy-Load Accordion
            # We look specifically inside the iframe for the button blocking our data
            past_due_btn = assignment_frame.get_by_text("View assignments", exact=False).first
            
            # We give it a short timeout. If it's not there, maybe we don't have past due assignments.
            if past_due_btn.count() > 0:
                print("[Action] Found collapsed 'Past due' section. Clicking to expand...")
                past_due_btn.click()
                time.sleep(3) # Wait for React to fetch and render the list items
            else:
                # Alternatively, try clicking the "Past due" tab itself if "View assignments" isn't a button
                past_due_tab = assignment_frame.get_by_text("Past due", exact=True).first
                if past_due_tab.count() > 0:
                    print("[Action] Clicking 'Past due' tab to expand...")
                    past_due_tab.click()
                    time.sleep(3)

            # 4. Extract the Actual Assignments
            print("\n--- EXTRACTING ASSIGNMENT DATA ---")
            
            # Now that the UI is expanded, we grab all list items inside the IFRAME
            assignment_elements = assignment_frame.get_by_role("listitem").all()
            
            if not assignment_elements:
                print("[Warning] Still 0 list items. Dumping raw iframe text for debugging:")
                print(repr(assignment_frame.locator("body").inner_text()[:1000]))
            else:
                for i, element in enumerate(assignment_elements):
                    text = element.inner_text().strip()
                    if text:
                        print(f"\n[Assignment {i}]")
                        print(repr(text))
            
            print("----------------------------------")
            
        except Exception as e:
            print(f"[Error] Failed during UI interaction inside frame: {e}")

        time.sleep(5)
        browser.close()

if __name__ == "__main__":
    extract_assignments()