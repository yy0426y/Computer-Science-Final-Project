#pip install openai
#pip install flask
#Run python app.py  in the terminal and nevigate to  http://127.0.0.1:5000 in your browser
import json
import os
import time
from datetime import timedelta, datetime
from pathlib import Path
from string import Template
import pandas as pd

# for poe 
import fastapi_poe as fp
import asyncio
import openai
import requests

from flask import Flask, render_template, jsonify, request

from openai import OpenAI
app = Flask(__name__)

# set path and api key
DATA_PATH = "data/filtered_hybrid_dataset_news.csv"
df = pd.read_csv(DATA_PATH, parse_dates=["Date"]).sort_values(["Stock_ID", "Date"])
DEFAULT_DAYS = 300
MAX_EXTENSION_TIMES = 2  
POE_API_KEY = ""
# POE_BOT_NAME = "GPT-4o" 
POE_BOT_NAME = "Grok-4"

BASE_DATA_DIR = "data/train_data"
CACHE_ROOT_DIR = "data/cache"

ANALYSIS_TEMPLATE_PATH = "data/stock_analysis_template.txt"
dataset3 = pd.read_csv(DATA_PATH, parse_dates=["Date"]).sort_values(["Stock_ID", "Date"])

ADVICE_FILE = "data/advice.csv"

# match company name with stock symbol
company_names = {

    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corporation",
    "NVDA": "NVIDIA Corporation",
    "AMZN": "Amazon.com, Inc.",
    "GOOGL": "GOOGL (Alphabet Inc.)",
    "META": "META (Meta Platforms, Inc.)",

}
# Initialize Flask app

@app.route("/")
def index():
    # Prepare stock data for rendering
    advice_data = pd.read_csv(ADVICE_FILE).sort_values(["Stock_Symbol"])
    stocks = []
    for symbol in df["Stock_ID"].unique():
        print(" symbol ===>", symbol)
        symbol_df = df[df["Stock_ID"] == symbol].tail(1)
        # Get the latest advice for the stock symbol
        _advice_data = advice_data[advice_data["Stock_Symbol"] == symbol]
        print(_advice_data)
        latest_advice = _advice_data.iloc[-1]
        print(latest_advice)

        stocks.append({
            "symbol": symbol,
            "close": symbol_df["Close"].values[0],
            "pe_ratio": symbol_df["PE_Ratio"].values[0],
            "net_profit": symbol_df["Net_Profit_Ratio"].values[0], 
            "debt_to_equity": symbol_df["Debt_to_Equity"].values[0],
            "roe": symbol_df["ROE"].values[0],
            "rsi": symbol_df["RSI"].values[0],
            "macd": symbol_df["MACD"].values[0],
            "sma": symbol_df["SMA"].values[0],
            "sentiment": symbol_df["Ticker_Sentiment"].values[0],
            "action": latest_advice['Recommendation']
        })
    return render_template("index.html", stocks=stocks)

@app.route("/stock/<symbol>")
def stock_detail(symbol):
    # Fetch stock data for the given symbol
    stocks = []
    for _symbol in dataset3["Stock_ID"].unique():
        stocks.append({
            "symbol": _symbol
        })

    
    today = datetime.now().strftime("%Y-%m-%d")

    # value stock data for the given symbol
    stock_data = dataset3[dataset3["Stock_ID"] == symbol].sort_values("Date")

    # get the latest technical indicators
    latest_row = stock_data.iloc[-1]
    technical_indicators = {
        "RSI": round(latest_row["RSI"], 2),
        "MACD": round(latest_row["MACD"], 4),  
        "SMA": round(latest_row["SMA"], 2),
        "PE": round(latest_row["PE_Ratio"], 2),
        "NP": round(latest_row["Net_Profit_Ratio"], 2),
        "DTE": round(latest_row["Debt_to_Equity"], 2),
        "ROE": f"{round(latest_row['ROE'] * 100, 2)}%",
        "TS": f"{round(latest_row['Ticker_Sentiment'] * 100, 2)}%",
    }

    advice_data = pd.read_csv(ADVICE_FILE).sort_values(["Stock_Symbol"])
    _advice_data = advice_data[advice_data["Stock_Symbol"] == symbol]
    latest_advice = _advice_data.iloc[-1]
    action = latest_advice['Recommendation']

    advice = fetch_poe_advice3(symbol)
    price_direction = latest_advice['Price_Direction']
    price_direction_percent = latest_advice['Predicted_Change_Percent']
    inter_pretation = f'{symbol} is likely to {price_direction} by {price_direction_percent}%'

    return render_template("stock.html", symbol=symbol, stocks=stocks, date=today, advice=advice, 
                           action=action,inter_pretation=inter_pretation,
                           tech_ind=technical_indicators, data=stock_data.to_dict(orient="records"),
                           data_days=DEFAULT_DAYS)



#Helper function to fetch advice from Poe API
def fetch_poe_advice3(stock_code):
    """check cache first, if not exist or invalid, call poe api to get advice and cache it"""
    cache_dir = ensure_cache_dir(stock_code)
    cache_file = cache_dir / "poe_advice_cache3.json"

    # ensure cache directory exists
    use_cache = False  # default to not use cache
    cached_advice = None

    # check if cache file exists
    if cache_file.exists():
        try:
            # read cache file
            with open(cache_file, "r", encoding="utf-8") as f:
                cached_data = f.read().strip()  # read and strip whitespace

            # Condition 1: Cache file exists but is empty → Cache invalid
            if not cached_data:
                print("Cache file exists but is empty, skipping cache")
            else:
                # parse JSON
                cached_advice = json.loads(cached_data)

                # condition 2: Cache file exists but is not valid JSON → Cache invalid
                if "advice" not in cached_advice or not isinstance(cached_advice["advice"], str) or not cached_advice[
                    "advice"].strip():
                    print("Cache file exists but is advice not exist or advice is empty, skipping cache")
                else:
                    # cache file exists and is valid
                    use_cache = True
                    print("use cache")
        except Exception as e:
            print(f": error reading cache file:{str(e)}，skipping cache")

    if use_cache and cached_advice:
        # use cached advice
        return {"prompt": cached_advice["prompt"], "advice": cached_advice["advice"]}
    else:
        # no cache or cache invalid, call Poe API to get advice

        print("=== ask Poe ===")
        try:
            _advice_file = ADVICE_FILE
            advice_data = pd.read_csv(_advice_file).sort_values(["Stock_Symbol"])
            advice_data = advice_data[advice_data["Stock_Symbol"] == stock_code]

            latest_advice = advice_data.iloc[-1]
            print(latest_advice)

            is_data_empty = False
            if latest_advice.empty:
                is_data_empty = True

            _res = {}
            print(is_data_empty)
            if is_data_empty:
                prompt_file = "data/prompt.txt"

                file_path = "data/"

                file_model_evaluation = "model_evaluation_summary.csv"
                file_detailed_stock_predictions = "detailed_stock_predictions_real_prices.csv"
                file_hybrid_dataset_news = "filtered_hybrid_dataset_news.csv"

                file_model = f"{file_path}/{file_model_evaluation}"
                detailed_stock_predictions = f"{file_path}/{file_detailed_stock_predictions}"
                file_hybrid_dataset_news = f"{file_path}/{file_hybrid_dataset_news}"

                model_data = pd.read_csv(f"{file_path}/{file_model_evaluation}",
                                         parse_dates=["Training_Completed"]).sort_values(["Training_Completed"])
                _latest_row = model_data.iloc[-1]

                tech_indic = _latest_row['tech_corr_avg']
                fundamental = _latest_row['tech_corr_avg']
                sentiment = _latest_row['sentiment_corr_avg']
                top_correlated_features = _latest_row['top_correlated_features']

                data_num = 20
                model_data = pd.read_csv(file_model).head(data_num)
                predictions_data = pd.read_csv(detailed_stock_predictions).head(data_num)
                dataset_data = pd.read_csv(file_hybrid_dataset_news).head(data_num)

            # Converts data to structured format
                def get_text(df_data):
                    # header column name
                    headers = df_data.columns.tolist()
                    # rows data
                    rows = df_data.to_numpy().tolist()
                    # combine header and rows
                    return [headers] + rows
                
                print(get_text(model_data))

                variables = {
                    "tech_indic": tech_indic,
                    "fundamental": fundamental,
                    "sentiment": sentiment,
                    "top_correlated_features": top_correlated_features,
                    "file_model_evaluation": get_text(model_data),
                    "file_detailed_stock_predictions": get_text(predictions_data),
                    "file_hybrid_dataset_news": get_text(dataset_data),
                    "stock_code": stock_code,
                }
                msg_prompt = replace_variables(prompt_file, variables)

                print(variables)

                # attachment_file_model = fp.upload_file_sync(file=open(file_model, "rb"), api_key=POE_API_KEY)
                # attachment_detailed_stock_predictions = fp.upload_file_sync(file=open(detailed_stock_predictions, "rb"),
                #                                                             api_key=POE_API_KEY)
                # attachment_hybrid_dataset_news = fp.upload_file_sync(file=open(file_hybrid_dataset_news, "rb"),
                #                                                      api_key=POE_API_KEY)
                # attachments = [attachment_file_model, attachment_detailed_stock_predictions, attachment_hybrid_dataset_news]

                message = fp.ProtocolMessage(role="user", content=msg_prompt)

                full_response = ""
                for partial in fp.get_bot_response_sync(messages=[message], bot_name=POE_BOT_NAME, api_key=POE_API_KEY):
                    print("partial ", partial.text, "\n")
                    full_response += partial.text

                _res = {"prompt": msg_prompt, "advice": full_response}
            else:
                #_advice = latest_advice.to_dict()
                # load explaination template
                # template = load_template(ANALYSIS_TEMPLATE_PATH)
                # _advice = generate_report_from_template(template, _advice)
                _advice = latest_advice['Key_Reasoning']
                _advice = _advice.replace(',', ',\n')
                _res = {"prompt": '', "advice": _advice}

            # make  cache directory  for advice
            cache_dir.mkdir(parents=True, exist_ok=True)  

            print("cache_file ", cache_file)
            # save to cache file
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump({
                    "mtime": time.time(),  
                    "advice": _res['advice'],
                    "prompt": _res['prompt']
                }, f, ensure_ascii=False, indent=2)

            return _res

        except Exception as e:
            print("Error: ", e)
            return {"prompt": "", "advice": "request Error！"}    

# Helper function 


def ensure_cache_dir(stock_code):
    # ensure cache directory exists
    print("=ensure_cache_dir=", stock_code)
    cache_dir = get_stock_cache_dir(stock_code)
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir

def get_stock_cache_dir(stock_code):
    """get cache directory for a stock code"""
    return Path(CACHE_ROOT_DIR) / stock_code



def replace_variables(file_path, variables):
    """
    read file content and replace variables in the format {$var} with their corresponding values from the variables dictionary.

    parameters:
        file_path 
        variables: name-value variables to replace
    返回:
        替换后的内容字符串
    """
    try:
        # read file content
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()

        # replace variables
        for var_name, value in variables.items():
            # handle both {$var} and ${var} formats
            placeholder = f"{{${var_name}}}"
            content = content.replace(placeholder, str(value))

        return content

    except FileNotFoundError:
        print(f"Error: File {file_path} Not Found.")
        return None
    except Exception as e:
        print(f"Error occor during replace variable: {str(e)}")
        return None



@app.route("/api/kline-data", methods=['GET'])
def get_stock_kline_data():
    try:
        # 1. get request parameters
        symbol = request.args.get("symbol")  # stock symbol
        start_date = request.args.get("startDate")  
        end_date = request.args.get("endDate")  

        # check if there are （Date, Stock_ID, Close, RSI, MACD, SMA,Sentiment）
        required_columns = ["Date", "Stock_ID", "Close", "PE_Ratio", "Net_Profit_Ratio", "Debt_to_Equity", "ROE",
                            "RSI", "MACD", "SMA", "Ticker_Sentiment"]

        # load dataset
        dataset = dataset3

        missing_columns = [col for col in required_columns if col not in dataset.columns]
        if missing_columns:
            return jsonify({"code": 500, "msg": f"CSV missing：{missing_columns}"}), 500
            

        # sort dataset by date
        stock_df = dataset[dataset["Stock_ID"] == symbol].copy()
        stock_df["Date"] = pd.to_datetime(stock_df["Date"])  
        stock_df = stock_df.sort_values("Date").reset_index(drop=True)  

        # 2. filter by date range
        end_date = datetime.today()  
        start_date = end_date - timedelta(days=DEFAULT_DAYS)  

        if 'startDate' in request.args:
            start_date_str = request.args.get('startDate')
            try:
                start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
            except ValueError:
                return jsonify({"code": 400, "msg": "startDate format error（ YYYY-MM-DD）"}), 400

        if 'endDate' in request.args:
            end_date_str = request.args.get('endDate')
            try:
                end_date = datetime.strptime(end_date_str, "%Y-%m-%d")
            except ValueError:
                return jsonify({"code": 400, "msg": "endDate format error（ YYYY-MM-DD）"}), 400

        filtered_by_range = stock_df[
            (stock_df["Date"] >= start_date) &
            (stock_df["Date"] <= end_date)
            ].copy()

        # fetch data function with date range
        def fetch_data(start, end):
            """fetch data between start and end date and sort by date ascending"""
            data = stock_df[(stock_df["Date"] >= start) & (stock_df["Date"] <= end)].copy()
            if not data.empty:
                data = data.sort_values("Date") 
            return data

        
        # handle data empty or insufficient data
        if filtered_by_range.empty:
            latest_date = stock_df["Date"].max()
            
            fallback_start = latest_date - timedelta(days=DEFAULT_DAYS)
            filtered_data = fetch_data(fallback_start, latest_date)
            
            if filtered_data.empty:
                filtered_data = stock_df.copy()
        else:
            filtered_data = filtered_by_range

            # check if data count is less than DEFAULT_DAYS
            current_count = len(filtered_by_range)
            if current_count < DEFAULT_DAYS:
                #   need to extend data
                need_extend_count = DEFAULT_DAYS - current_count
                #   rexord loaded date range
                loaded_start = filtered_by_range["Date"].min()
                loaded_end = filtered_by_range["Date"].max()
                extended_data = []

                #  loop to extend data backward
                for _ in range(MAX_EXTENSION_TIMES):
                    
                    extend_days = max(need_extend_count, DEFAULT_DAYS) 
                    new_start = loaded_start - timedelta(days=extend_days)
                    
                    new_part = fetch_data(new_start, loaded_start - timedelta(days=1))  
                    if new_part.empty:
                        break 
                    extended_data.append(new_part)
                    loaded_start = new_part["Date"].min()
                    need_extend_count -= len(new_part)
                    if need_extend_count <= 0:
                        break 

             

              
                if extended_data:
                    extended_data = pd.concat(extended_data, ignore_index=True)
                    final_data = pd.concat([extended_data, filtered_by_range], ignore_index=True)
                    # remove duplicates and sort by date
                    filtered_data = final_data.drop_duplicates(subset="Date").sort_values("Date")

        # ascending
        filtered_data_sorted = filtered_data.sort_values("Date", ascending=False)
        final_data = filtered_data_sorted.sort_values("Date").reset_index(drop=True)

        if stock_df.empty:
            return jsonify({"code": 404, "msg": "未找到目标股票数据"}), 404

        # 3. get the latest technical indicators
        latest_row = final_data.iloc[-1]
        technical_indicators = {
            "RSI": round(latest_row["RSI"], 2),
            "MACD": round(latest_row["MACD"], 4),  
            "SMA": round(latest_row["SMA"], 2)
        }

        # 4. 
        chart_data = {
            "dates": final_data["Date"].dt.strftime("%Y-%m-%d").tolist(), 
            "close": final_data["Close"].round(2).tolist(),  
            "macd": final_data["MACD"].round(4).tolist(),  
            "rsi": final_data["RSI"].round(2).tolist(),
            "sma": final_data["SMA"].round(2).tolist(),
            "roe": final_data["ROE"].round(2).tolist(),
            "sentiment": final_data["Ticker_Sentiment"].round(2).tolist(),
        }

        return jsonify({
            "code": 200,
            "msg": "success",
            "technical_indicators": technical_indicators,
            "chart_data": chart_data,
            "ollama_analysis": "",
            "time_range": {
                "start": start_date,
                "end": end_date
            }
        })
    except Exception as e:
        return jsonify({"code": 500, "msg": f"error：{str(e)}"}), 500


if __name__ == "__main__":
    app.run(debug=True)