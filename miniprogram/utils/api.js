const { BASE_URL } = require('./config')

function request(path, { method = 'GET', data = {}, timeout = 10000 } = {}) {
  return new Promise((resolve, reject) => {
    const token = wx.getStorageSync('token')
    wx.request({
      url: BASE_URL + path,
      method,
      data,
      timeout,
      header: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: 'Bearer ' + token } : {})
      },
      success(res) {
        if (res.statusCode === 401) {
          wx.removeStorageSync('token')
          wx.removeStorageSync('userInfo')
          wx.reLaunch({ url: '/pages/login/login' })
          reject(new Error('请先登录'))
        } else if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data)
        } else {
          const msg = res.data && res.data.detail ? res.data.detail : `请求失败(${res.statusCode})`
          wx.showToast({ title: msg, icon: 'none', duration: 2500 })
          reject(new Error(msg))
        }
      },
      fail(err) {
        const timedOut = err && err.errMsg && err.errMsg.indexOf('timeout') >= 0
        wx.showToast({
          title: timedOut ? '生成时间较长，请重试' : '网络错误，请检查后端服务是否启动',
          icon: 'none',
          duration: 2500
        })
        reject(err)
      }
    })
  })
}

module.exports = {
  BASE_URL,
  get: (path, data, opts) => request(path, Object.assign({ method: 'GET', data }, opts)),
  post: (path, data, opts) => request(path, Object.assign({ method: 'POST', data }, opts)),
  put: (path, data, opts) => request(path, Object.assign({ method: 'PUT', data }, opts)),
  del: (path, opts) => request(path, Object.assign({ method: 'DELETE' }, opts))
}
