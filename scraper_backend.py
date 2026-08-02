import re

from playwright.sync_api import TimeoutError, sync_playwright


def extract_hours(page) -> str:
    days_of_week = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

    try:
        arrow = page.locator('[aria-label="Show open hours for the week"]').first
        if arrow.count() > 0:
            arrow.click(force=True)
            page.wait_for_timeout(1000)

            rows = page.locator('table tr').all()
            if len(rows) > 0:
                weekly_timings = []
                for row in rows:
                    line = row.inner_text().replace('\n', ' ').replace('\u202f', ' ').strip()

                    if any(day in line for day in days_of_week):
                        line = re.sub(r'[^\w\s:–-]', '', line)
                        for day in days_of_week:
                            line = line.replace(day, f"{day} ")

                        line = re.sub(r'\s+', ' ', line).strip()
                        weekly_timings.append(line)

                if weekly_timings:
                    return ' | '.join(weekly_timings)
    except Exception:
        pass

    try:
        status = page.locator('span:has-text("Closes"), span:has-text("Opens"), span:has-text("Open")').first
        if status.count() > 0:
            line = status.inner_text().replace('\u202f', ' ').strip()
            return re.sub(r'[^\w\s:–-]', '', line).strip()
    except Exception:
        pass

    try:
        container = page.locator('[data-item-id="oh"]').first
        if container.count() > 0:
            line = container.inner_text().replace('\n', ' ').replace('\u202f', ' ').strip()
            return re.sub(r'[^\w\s:–-]', '', line).strip()
    except Exception:
        pass

    return 'Not Available'


def map_leads_scrapping(query: str, limit: int, result_list: list):
    formatted_query = query.replace(" ", '+')
    url = f"https://www.google.com/maps/search/{formatted_query}"

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        page.goto(url)

        try:
            page.wait_for_selector('a[href*="/maps/place/"]', timeout=15000)

            results_panel = page.locator('div[role="feed"]').first
            last_count = 0
            retries = 0
            max_retries = 5

            while True:
                listings = page.locator('a[href*="/maps/place/"]').all()
                current_count = len(listings)

                if current_count >= limit:
                    break

                if current_count == last_count:
                    retries += 1
                    if retries >= max_retries:
                        break
                else:
                    retries = 0

                last_count = current_count

                if results_panel.count() > 0:
                    results_panel.evaluate("node => node.scrollTop = node.scrollHeight")

                page.wait_for_timeout(2000)

            listings = page.locator('a[href*="/maps/place/"]').all()
            basic_info = []
            for index in range(min(limit, len(listings))):
                name = listings[index].get_attribute('aria-label')
                link = listings[index].get_attribute('href')
                if link:
                    basic_info.append((name, link))

            for name, link in basic_info:
                phone_no = 'Not Available'
                timing = 'Not Available'
                website = 'Not Available'

                try:
                    page.goto(link, timeout=15000, wait_until="domcontentloaded")
                    page.wait_for_selector('h1', timeout=10000)
                    page.wait_for_timeout(1500)

                    phone_locator = page.locator('button[data-item-id^="phone:"]')
                    if phone_locator.count() > 0:
                        raw_phone = phone_locator.first.inner_text()
                        phone_no = re.sub(r'[^\d+\s()-]', '', raw_phone).strip()
                        if not phone_no:
                            phone_no = 'Not Available'

                    timing = extract_hours(page)

                    website_locator = page.locator('a[data-item-id="authority"]')
                    if website_locator.count() > 0:
                        website = website_locator.first.get_attribute('href')

                except TimeoutError:
                    pass
                except Exception:
                    pass

                result_list.append({
                    'Business Name': name,
                    'Phone Number': phone_no,
                    'Timings': timing,
                    'Website': website,
                    'Maps URL': link,
                })

        except TimeoutError:
            result_list.append({"error": "Your network connection is weak or the page took too long."})
        except Exception as error:
            result_list.append({"error": f"An Error occurred: {error}"})
        finally:
            browser.close()


def run_in_thread(user_query, user_limits, shared_state):
    """Run the scraper and update the frontend's shared progress state."""
    try:
        map_leads_scrapping(user_query, user_limits, shared_state["results"])
    except Exception as error:
        shared_state["results"].append({"error": f"An Error occurred: {error}"})
    finally:
        shared_state["is_scraping"] = False
        shared_state["done"] = True
