import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


pytestmark = pytest.mark.e2e
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def find_available_port() -> int:
    with socket.socket() as server_socket:
        server_socket.bind(("127.0.0.1", 0))
        return server_socket.getsockname()[1]


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    port = find_available_port()
    base_url = f"http://127.0.0.1:{port}"
    database_path = tmp_path_factory.mktemp("e2e-data") / "tickets.db"
    environment = os.environ.copy()
    environment["DATABASE_URL"] = f"sqlite:///{database_path.as_posix()}"
    environment.setdefault("GROQ_API_KEY", "selenium-test-key")

    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("E2E test server exited before becoming ready")
        try:
            if httpx.get(base_url, timeout=0.5).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.1)
    else:
        process.terminate()
        raise RuntimeError("E2E test server did not become ready")

    yield base_url

    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


@pytest.fixture
def browser():
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1440,1000")
    driver = webdriver.Chrome(options=options)

    yield driver

    driver.quit()


def test_home_page_exposes_ticket_and_agent_panels(browser, live_server):
    browser.get(live_server)

    assert browser.title == "AI Ticket Agent"
    assert browser.find_element(By.ID, "ticketList").is_displayed()
    assert browser.find_element(By.ID, "messageInput").is_displayed()
    assert browser.find_element(By.ID, "createTicketButton").is_displayed()


def test_user_can_create_and_filter_ticket(browser, live_server):
    browser.get(live_server)
    wait = WebDriverWait(browser, 10)

    browser.find_element(By.ID, "createTicketButton").click()
    wait.until(EC.visibility_of_element_located((By.ID, "createTicketModal")))

    browser.find_element(By.ID, "ticketTitleInput").send_keys(
        "VPN Selenium 故障"
    )
    Select(browser.find_element(By.ID, "ticketPriorityInput")).select_by_value(
        "high"
    )
    browser.find_element(By.ID, "submitCreateTicketButton").click()

    wait.until(
        EC.text_to_be_present_in_element(
            (By.ID, "ticketList"),
            "VPN Selenium 故障",
        )
    )
    assert "high" in browser.find_element(By.ID, "ticketList").text

    search_input = browser.find_element(By.ID, "searchInput")
    search_input.send_keys("VPN")
    assert len(browser.find_elements(By.CLASS_NAME, "ticket-card")) == 1

    search_input.clear()
    search_input.send_keys("不存在的工单")
    wait.until(EC.text_to_be_present_in_element((By.ID, "ticketList"), "暂无工单"))
