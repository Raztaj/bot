import time
import json
import random
import re
import string
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

def load_knowledge_base(file_path: str) -> dict:
    """Loads the knowledge base from a JSON file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def normalize_text(text: str) -> str:
    """
    Normalizes the text by converting to lowercase, removing punctuation,
    and stripping extra whitespace.
    """
    text = text.lower()
    text = text.translate(str.maketrans('', '', string.punctuation))
    text = re.sub(r'\s+', ' ', text).strip()
    text = text.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا')
    return text

def get_response(message: str, intents: dict) -> str:
    """
    Finds a matching response for the user's message from the knowledge base.
    """
    normalized_message = normalize_text(message)
    for intent in intents['intents']:
        if intent['tag'] == 'default':
            continue
        for pattern in intent['patterns']:
            normalized_pattern = normalize_text(pattern)
            if normalized_pattern in normalized_message:
                return random.choice(intent['responses'])

    for intent in intents['intents']:
        if intent['tag'] == 'default':
            return random.choice(intent['responses'])

    return "I'm sorry, I don't understand."

def main():
    """
    Main function to initialize and run the WhatsApp bot.
    """
    print("Initializing WhatsApp Bot...")

    try:
        knowledge_base = load_knowledge_base('knowledge_base.json')
        print("Knowledge base loaded successfully.")
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"Error loading knowledge base: {e}")
        return

    # --- Selenium Setup ---
    chrome_options = ChromeOptions()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
    chrome_options.add_argument("user-data-dir=selenium_user_data")

    service = ChromeService(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)

    # --- Login Logic ---
    driver.get("https://web.whatsapp.com/")
    print("WhatsApp Web opened in headless mode.")
    print("Please wait while we check for login status...")

    qr_code_xpath = "//div[@data-ref]"
    chat_list_xpath = "//div[@id='pane-side']"

    try:
        wait = WebDriverWait(driver, 60) # Increased wait time for login
        wait.until(
            EC.any_of(
                EC.presence_of_element_located((By.XPATH, qr_code_xpath)),
                EC.presence_of_element_located((By.XPATH, chat_list_xpath))
            )
        )
        try:
            driver.find_element(By.XPATH, qr_code_xpath)
            print("Login required. A screenshot of the QR code will be saved as 'whatsapp_qr.png'.")
            time.sleep(5)
            driver.save_screenshot("whatsapp_qr.png")
            print("Screenshot saved. This script will now exit. Please scan the QR code and then re-run the script.")
            driver.quit()
            return
        except NoSuchElementException:
            print("Session restored. Already logged in.")
    except TimeoutException:
        print("Error: Loading WhatsApp Web took too long.")
        driver.quit()
        return

    # --- Main Bot Loop ---
    print("Bot is now running. Monitoring for unread messages...")
    unread_marker_xpath = "//span[@data-testid='icon-unread-count']"
    message_text_xpath = "(//div[@role='row'])[last()]//span[contains(@class, 'selectable-text')]"
    input_box_xpath = "//div[@data-testid='conversation-compose-box-input']"

    try:
        while True:
            unread_chats = driver.find_elements(By.XPATH, unread_marker_xpath)

            if not unread_chats:
                print("No unread messages. Waiting...")
                time.sleep(5)
                continue # Continue the loop to check again

            print(f"Found {len(unread_chats)} unread chat(s).")
            first_unread = unread_chats[0]

            try:
                chat_container = first_unread.find_element(By.XPATH, "./ancestor::div[@role='listitem']")
                chat_container.click()
                print("Clicked on the first unread chat.")
                time.sleep(2)

                # Extract last message
                message_element = WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.XPATH, message_text_xpath))
                )
                message_text = message_element.text
                print(f"Received Message: '{message_text}'")

                # Get response from knowledge base
                response_text = get_response(message_text, knowledge_base)
                print(f"Bot Response: '{response_text}'")

                # Find input box and send message
                input_box = driver.find_element(By.XPATH, input_box_xpath)
                input_box.send_keys(response_text + Keys.ENTER)
                print("Sent response.")
                time.sleep(2) # Wait a moment after sending

            except Exception as e:
                print(f"Error processing chat: {e}")
                # It's safer to go back to the main page to avoid getting stuck
                driver.get("https://web.whatsapp.com/")
                WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.XPATH, chat_list_xpath)))

    except Exception as e:
        print(f"An error occurred in the main loop: {e}")
        driver.save_screenshot("main_loop_error.png")
    finally:
        print("Closing the bot.")
        driver.quit()

if __name__ == "__main__":
    main()
