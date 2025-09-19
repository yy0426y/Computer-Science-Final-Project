const symbol = window.SA._symbol;
const DATA_DAYS = window.SA.DATA_DAYS || 30;
// innitializa of charts
const closeChart = document.getElementById('chart-container');
const macdChart = document.getElementById('macd-chart');
const rsiChart = document.getElementById('rsi-chart');
//define drwawing canvas
const closeCtx = closeChart.getContext('2d');

const macdCtx = macdChart.getContext('2d');
const rsiCtx = rsiChart.getContext('2d');
const sentimentCtx = document.getElementById('sentiment-chart').getContext('2d');

const LOAD_DELAY = 300;
let currentData = {dates: [], close: [], macd: [], rsi: [], sma: [], sentiment:[]}; 
let currentTimeRange = {start: null, end: null}; 

// ------------------------------
// innitial data load
// ------------------------------
window.onload = async () => {
    initChart();
    loadInitialData(); // 
    // await fetchPoeAdvice2();
};

// ------------------------------
//  ECharts 
// ------------------------------
function initChart() {
    // render charts
    renderCloseChart(currentData);
    renderRsiChart(currentData);
    renderMacdChart(currentData);
    renderSentimentChart(currentData)
}

function loadInitialData() {
    // calculate date range
    const endDate = new Date();
    const startDate = new Date();
    startDate.setDate(endDate.getDate() - DATA_DAYS);

    fetchStockData(startDate, endDate)
        .then(data => {
            console.log(data);
            currentData = {
                dates: data.chart_data.dates,
                close: data.chart_data.close,
                macd: data.chart_data.macd,
                rsi: data.chart_data.rsi,
                sma: data.chart_data.sma,
                sentiment: data.chart_data.sentiment
            };
            currentTimeRange = data.time_range;

            initChart();
        })
        .catch(error => {
            console.error('innitailization fail:', error);
        });
}


// redraw when resixe
window.addEventListener('resize', () => {
    initChart();
});

// close price chart
function renderCloseChart(data) {
    
    if (window.closeChartInstance) {
        window.closeChartInstance.destroy();
    }
    //console.log(data)
    let _data = {
        labels: data.dates, values: data.rsi
    };
    // background gradient
    const gradient = closeCtx.createLinearGradient(0, 0, 0, 400);
    gradient.addColorStop(0, 'rgba(22, 93, 255, 0.1)');
    gradient.addColorStop(1, 'rgba(22, 93, 255, 0)');
    // create close price line chart
    window.closeChartInstance = new Chart(closeCtx, {
        type: 'line',
        data: {
            labels: _data.labels,
            datasets: [{
                type: 'line',
                label: 'close price',
                data: _data.values,
                borderColor: '#165DFF',
                backgroundColor: gradient,
                borderWidth: 2,
                pointBackgroundColor: '#74caf8',
                pointBorderColor: '#fff',
                pointBorderWidth: 1,
                pointRadius: 3,
                pointHoverRadius: 5,
                fill: true,
                tension: 0.1,
                yAxisID: 'y'
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            
            scales: {
                y: {
                    type: 'linear',
                    display: true,
                    position: 'left',
                    title: {
                        display: true,
                        text: 'Price ($)',
                        font: {
                            size: 11
                        }
                    },
                    grid: {
                        color: 'rgba(0, 0, 0, 0.05)'
                    },
                    ticks: {
                        font: {
                            size: 10
                        }
                    }
                },
                x: {
                    grid: {
                        display: false
                    },
                    ticks: {
                        maxRotation: 0,
                        autoSkip: true,
                        maxTicksLimit: 8,
                        font: {
                            size: 10
                        }
                    }
                }
            }, plugins: {
                tooltip: {
                    callbacks: {
                        label: function (context) {
                            const value = context.raw;
                            return `Close: $${value}`;
                        }
                    }
                }, legend: {
                    position: 'top'
                }
                
            }, 
            animation: {
                duration: 500, easing: 'easeOutQuart'
            }
        }
    });
}

// M
function renderMacdChart(data) {
    
    if (window.macdChartInstance) {
        window.macdChartInstance.destroy();
    }
    //console.log(data)
    let _data = {
        labels: data.dates, values: data.macd
    };
    // deine bar color
    // positive green, negative red
    const getColorByValue = (value) => {
        if (value < 0) return {
            background: 'rgba(220, 38, 38, 0.5)', border: 'rgba(220, 38, 38, 1)'
        };
        return {
            background: 'rgba(5, 150, 105,  0.5)', border: 'rgba(5, 150, 105,  1)'
        }
    };
    // 
    window.macdChartInstance = new Chart(macdCtx, {
        type: 'line',
        data: {
            labels: _data.labels,
            datasets: [{
                type: 'bar',
                label: 'MACD',
                data: _data.values,
                backgroundColor: _data.values.map(value => getColorByValue(value).background),
                borderColor: _data.values.map(value => getColorByValue(value).border),
                borderWidth: 1,
                order: 3, 
                yAxisID: 'y1'
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false, 
            
            scales: {
                y: {
                    beginAtZero: false,
                    ticks: {
                        stepSize: 10
                    },
                    grid: {
                        color: 'rgba(0, 0, 0, 0.05)'
                    }
                    
                }, x: {
                    grid: {
                        display: false
                    }
                }
            }, plugins: {
                tooltip: {
                    callbacks: {
                        label: function (context) {
                            const value = context.raw;
                            return `Macd: ${value}`;
                        }
                    }
                }, legend: {
                    position: 'top'
                }
                
            },
            animation: {
                duration: 500, easing: 'easeOutQuart'
            }
        }
    });
}

// Rsi chart
function renderRsiChart(data) {
    
    if (window.rsiChartInstance) {
        window.rsiChartInstance.destroy();
    }
    console.log(data)
    let _data = {
        labels: data.dates, values: data.rsi
    };

    const getColorByValue = (value) => {
        //define color
        if (value < 30) return {
            background: 'rgba(54,226,46, 0.2)', border: 'rgba(54,226,46, 1)'
        };
        if (value < 70) return {
            background: 'rgba(75, 192, 192, 0.2)', border: 'rgba(75, 192, 192, 1)'
        };
        return {
            background: 'rgba(255,18,18, 0.2)', border: 'rgba(255,18,18,1)'
        };
    };

    //rsi bar
    window.rsiChartInstance = new Chart(rsiCtx, {
        type: 'bar', data: {
            labels: _data.labels, datasets: [{
                label: 'RSI',
                data: _data.values,
                backgroundColor: _data.values.map(value => getColorByValue(value).background),
                borderColor: _data.values.map(value => getColorByValue(value).border),
                borderWidth: 1
            }]
        }, options: {
            responsive: true, maintainAspectRatio: false, 
            
            scales: {
                y: {
                    beginAtZero: false,
                    max: 100,
                    ticks: {
                        stepSize: 10
                    }, grid: {
                        color: 'rgba(0, 0, 0, 0.05)'
                    }
                    
                }, x: {
                    grid: {
                        display: false
                    }
                }
            }, plugins: {
                tooltip: {
                    callbacks: {
                        label: function (context) {
                            const value = context.raw;
                            let status = '';
                            if (value > 70) status = ' - 超买'; else if (value < 30) status = ' - 超卖'; else status = ' - 正常';
                            return `RSI: ${value}${status}`;
                        }
                    }
                }, legend: {
                    position: 'top'
                }
                
            }, 
            animation: {
                duration: 500, easing: 'easeOutQuart'
            }
        }
    });
}

// render senrtiment chart
function renderSentimentChart(data) {
    
    if (window.sentimentChartInstance) {
        window.sentimentChartInstance.destroy();
    }
    //console.log(data)
    let _data = {
        labels: data.dates, values: data.sentiment
    };
    // background
    const gradient = closeCtx.createLinearGradient(0, 0, 0, 400);
    gradient.addColorStop(0, 'rgba(22, 93, 255, 0.1)');
    gradient.addColorStop(1, 'rgba(22, 93, 255, 0)');
    //
    window.sentimentChartInstance = new Chart(sentimentCtx, {
        type: 'line',
        data: {
            labels: _data.labels,
            datasets: [{
                type: 'bar',
                label: 'Ticker Sentiment',
                data: _data.values,
                borderColor: 'rgba(210,185,33, 1)',
                backgroundColor: 'rgba(210,185,33, 0.2)',
                borderWidth: 2,
                fill: true,
                tension: 0.1,
                yAxisID: 'y'
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false, 
            
            scales: {
                y: {
                    type: 'linear',
                    display: true,
                    position: 'left',
                    title: {
                        display: true,
                        text: 'Ticker Sentiment',
                        font: {
                            size: 11
                        }
                    },
                    grid: {
                        color: 'rgba(0, 0, 0, 0.05)'
                    },
                    ticks: {
                        font: {
                            size: 10
                        }
                    }
                },
                x: {
                    grid: {
                        display: false
                    },
                    ticks: {
                        maxRotation: 0,
                        autoSkip: true,
                        maxTicksLimit: 8,
                        font: {
                            size: 10
                        }
                    }
                }
            }, plugins: {
                tooltip: {
                    callbacks: {
                        label: function (context) {
                            const value = context.raw;
                            return `Ticker Sentiment: ${value}`;
                        }
                    }
                }, legend: {
                    position: 'top'
                }
                
            }, 
            animation: {
                duration: 500, easing: 'easeOutQuart'
            }
        }
    });
}

// ------------------------------
// flech stock data
// ------------------------------
function fetchStockData(startDate, endDate) {
    return new Promise((resolve, reject) => {
        fetch(`/api/kline-data?symbol=${symbol}&startDate=${startDate.toISOString().split('T')[0]}&endDate=${endDate.toISOString().split('T')[0]}`)
            .then(response => {
                if (!response.ok) throw new Error(`HTTP Error：${response.status}`);
                return response.json();
            })
            .then(data => {
                if (data.code !== 200) throw new Error(data.msg);
                resolve(data);
            })
            .catch(error => {
                reject(error);
            });
    });
}

