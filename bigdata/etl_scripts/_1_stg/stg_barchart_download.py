from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.remote.shadowroot import ShadowRoot
import pandas as pd
from sqlalchemy.engine import Engine
import pytz
from etl_script.constants import HCM_TIMEZONE, DATETIME_FORMAT, LOCAL_TMP_DATA_DIR, BARCHART_LONDON_ROBUSTA_PRICE_FOLDER
from datetime import datetime
from etl_script.utility import remove_tmp_data_files, init_db
import os
from etl_script.SharePoint_utility import SharePoint__upload_file


def init_firefox_web_driver() -> WebDriver:
    geckodriver_path = r'/opt/geckodriver/geckodriver'
    options = Options()
    options.add_argument("--headless")
    service = Service(executable_path=geckodriver_path)
    return webdriver.Firefox(options=options, service=service)


def expand_shadow_element(driver: WebDriver, element: WebElement) -> ShadowRoot:
    shadow_root = driver.execute_script('return arguments[0].shadowRoot', element)
    return shadow_root

def float_convert(raw_data: str) -> float:
    # Convert the value into integer, retunr 0 if error
    if type(raw_data) is float:
        float_data = raw_data
    else:
        try:
            float_data = float(raw_data.replace(",", ""))
        except:
            float_data = 0
    return float_data

def ensure_tmp_dir():
    tmp_dir = os.path.join(LOCAL_TMP_DATA_DIR, "barchart")
    os.makedirs(tmp_dir, exist_ok=True)
    return tmp_dir

def download_barchart_london_robusta() -> None:
    engine = init_db()
    hcm_tz = pytz.timezone(HCM_TIMEZONE)
    now = datetime.now(hcm_tz).strftime("%Y-%m-%d_%H-%M-%S")
    barchart_london_robusta_url = 'https://www.barchart.com/futures/quotes/RM*0/futures-prices?timeFrame=daily'

    driver = init_firefox_web_driver()
    driver.get(barchart_london_robusta_url)
    
    bc_data_grid = driver.find_element(by=By.CSS_SELECTOR, value='bc-data-grid')
    bc_data_grid_shadow_root = expand_shadow_element(driver, bc_data_grid)
    grid: WebElement = bc_data_grid_shadow_root.find_element(by=By.CSS_SELECTOR, value='#_grid')
    grid_header = grid.find_elements(by=By.CSS_SELECTOR, value='#_grid > div._header > div')
    grid_header = grid_header[1:len(grid_header) - 1]

    headers = []
    for header_cell in grid_header:
        header = header_cell.find_element(by=By.CSS_SELECTOR, value='span > div > div').text
        headers.append(header)

    grid_rows = grid.find_elements(by=By.CSS_SELECTOR, value='set-class.row')
    data = []
    for grid_row in grid_rows:
        contract_symbol = driver.execute_script(
            "return arguments[0].querySelector('div._cell.contractSymbol > a > text-binding').shadowRoot.innerHTML", grid_row
        )
        last_price = float_convert(driver.execute_script(
            "return arguments[0].querySelector('div._cell.dailyLastPrice > text-binding').shadowRoot.innerHTML", grid_row
        ))
        price_change = driver.execute_script(
            "return arguments[0].querySelector('div._cell.dailyPriceChange > text-binding').shadowRoot.innerHTML", grid_row
        )
        open_price = float_convert(driver.execute_script(
            "return arguments[0].querySelector('div._cell.dailyOpenPrice > text-binding').shadowRoot.innerHTML", grid_row
        ))
        high_price = float_convert(driver.execute_script(
            "return arguments[0].querySelector('div._cell.dailyHighPrice > text-binding').shadowRoot.innerHTML", grid_row
        ))
        low_price = float_convert(driver.execute_script(
            "return arguments[0].querySelector('div._cell.dailyLowPrice > text-binding').shadowRoot.innerHTML", grid_row
        ))
        previous_price = float_convert(driver.execute_script(
            "return arguments[0].querySelector('div._cell.dailyPreviousPrice > text-binding').shadowRoot.innerHTML", grid_row
        ))
        volume = float_convert(driver.execute_script(
            "return arguments[0].querySelector('div._cell.dailyVolume > text-binding').shadowRoot.innerHTML", grid_row
        ))
        open_interest = float_convert(driver.execute_script(
            "return arguments[0].querySelector('div._cell.dailyOpenInterest > text-binding').shadowRoot.innerHTML", grid_row
        ))
        trade_time = datetime.strptime(driver.execute_script(
            "return arguments[0].querySelector('div._cell.dailyDate1dAgo > text-binding').shadowRoot.innerHTML", grid_row
        ), '%m/%d/%y')

        data.append([contract_symbol, last_price, price_change, open_price, high_price, low_price,
                     previous_price, volume, open_interest, trade_time])

    driver.quit()

    # Tạo DataFrame
    df_barchart_london_robusta = pd.DataFrame(
        data=data,
        columns=["Contract", "Last", "Change", "Open", "High", "Low", "Previous", "Volume", "Open Interest", "Time"]
    )
    df_barchart_london_robusta["mo"] = range(1, len(df_barchart_london_robusta) + 1)

    # Rút gọn contract chỉ lấy 3 ký tự cuối của phần trước dấu cách
    df_barchart_london_robusta["Contract"] = df_barchart_london_robusta["Contract"].apply(
        lambda x: x.split(" ")[0][-3:] if isinstance(x, str) else x
    )

    # Xuất CSV
    tmp_dir = ensure_tmp_dir()
    output_path = os.path.join(tmp_dir, f"barchart_london_robusta_{now}.csv")
    df_barchart_london_robusta.to_csv(output_path, index=False, encoding="utf-8-sig")

     # Upload lên SharePoint
    print(output_path)
    SharePoint__upload_file(output_path, BARCHART_LONDON_ROBUSTA_PRICE_FOLDER)
    print("[OK] uploaded to SharePoint")
    remove_tmp_data_files([output_path])


if __name__ == '__main__':
    script_name = os.path.basename(__file__)
    print(f"[EXECUTING SCRIPT] {script_name}")

    download_barchart_london_robusta()