import os

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

BASE_URL = os.environ.get("BASE_URL", "http://web:8000")
SELENIUM_URL = os.environ.get("SELENIUM_URL", "http://selenium:4444")


@pytest.fixture
def base_url() -> str:
    return BASE_URL


@pytest.fixture
def driver():
    """A fresh headless Chrome (running in the selenium container) for every test."""
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    browser = webdriver.Remote(command_executor=SELENIUM_URL, options=options)
    browser.implicitly_wait(5)
    yield browser
    browser.quit()
