import uuid

from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


def unique(prefix: str) -> str:
    return f"{prefix} {uuid.uuid4().hex[:8]}"


def add_task(driver, title: str, subject: str = "Cloud Computing") -> None:
    driver.find_element(By.ID, "title").send_keys(title)
    driver.find_element(By.ID, "subject").send_keys(subject)
    driver.find_element(By.ID, "add-task").click()


def wait_for(driver, condition):
    """Forms submit and the page reloads, so poll until the new page shows the result."""
    wait = WebDriverWait(driver, 10, ignored_exceptions=(StaleElementReferenceException,))
    return wait.until(condition)


def title_xpath(title: str) -> str:
    return f"//span[@class='task-title'][normalize-space()='{title}']"


def task_row(driver, title: str):
    row = f"//li[contains(@class,'task')][.{title_xpath(title)}]"
    return driver.find_element(By.XPATH, row)


def test_page_title_and_heading(driver, base_url):
    driver.get(base_url)
    assert driver.title == "Study Board"
    assert driver.find_element(By.TAG_NAME, "h1").text == "Study Board"
    # the byline is styled in upper case, and Selenium returns the rendered text
    assert "m. shiraz kamran" in driver.find_element(By.CLASS_NAME, "byline").text.lower()


def test_add_task_appears_in_list(driver, base_url):
    title = unique("Revise Jenkins")
    driver.get(base_url)
    add_task(driver, title)
    row = task_row(driver, title)
    assert row.find_element(By.CLASS_NAME, "task-subject").text.upper() == "CLOUD COMPUTING"


def test_task_is_stored_in_database(driver, base_url):
    """A fresh page load re-reads the row from PostgreSQL, so the task must still be there."""
    title = unique("Persist me")
    driver.get(base_url)
    add_task(driver, title)
    driver.get(base_url)
    assert task_row(driver, title).is_displayed()


def test_complete_task_marks_it_done(driver, base_url):
    title = unique("Finish lab")
    driver.get(base_url)
    add_task(driver, title)
    task_row(driver, title).find_element(By.CLASS_NAME, "tick").click()
    wait_for(driver, lambda d: "done" in task_row(d, title).get_attribute("class").split())


def test_remove_task_deletes_it(driver, base_url):
    title = unique("Delete me")
    driver.get(base_url)
    add_task(driver, title)
    task_row(driver, title).find_element(By.CLASS_NAME, "remove").click()
    wait_for(driver, lambda d: not d.find_elements(By.XPATH, title_xpath(title)))
