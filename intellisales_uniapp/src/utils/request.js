const DEFAULT_TIMEOUT = 30000

function getBaseUrl() {
  return uni.getStorageSync('apiBaseUrl') || 'http://127.0.0.1:8000/api/v1'
}

export function request(options) {
  return new Promise((resolve, reject) => {
    uni.request({
      url: `${getBaseUrl()}${options.url}`,
      method: options.method || 'GET',
      data: options.data || {},
      header: {
        'Content-Type': 'application/json',
        Authorization: uni.getStorageSync('token') || '',
        ...(options.header || {})
      },
      timeout: options.timeout || DEFAULT_TIMEOUT,
      success: (response) => {
        const body = response.data || {}
        if (response.statusCode >= 200 && response.statusCode < 300 && body.code === 0) {
          resolve(body.data)
          return
        }
        reject(body)
      },
      fail: (error) => {
        reject(error)
      }
    })
  })
}

export function createAiEntrySession(data) {
  return request({
    url: '/ai-entry/sessions',
    method: 'POST',
    data
  })
}
