const api = require('../../utils/api')

Page({
  data: {
    nickname: '',
    loading: false
  },

  onNickname(e) {
    this.setData({ nickname: e.detail.value })
  },

  onLogin() {
    if (this.data.loading) return
    this.setData({ loading: true })
    wx.login({
      success: (res) => {
        if (!res.code) {
          this.setData({ loading: false })
          wx.showToast({ title: '获取登录凭证失败', icon: 'none' })
          return
        }
        api.post('/api/auth/login', {
          code: res.code,
          nickname: this.data.nickname.trim() || undefined
        }).then((data) => {
          wx.setStorageSync('token', data.token)
          wx.setStorageSync('userInfo', data.user)
          getApp().globalData.userInfo = data.user
          // 清理旧版按日期缓存（不含用户ID），避免新旧账号数据混淆
          const keys = (wx.getStorageInfoSync().keys || []).filter((k) => k.indexOf('cache_records_') === 0 && k.indexOf('cache_records_' + data.user.id + '_') !== 0)
          keys.forEach((k) => wx.removeStorageSync(k))
          wx.showToast({ title: '登录成功', icon: 'success' })
          wx.switchTab({ url: '/pages/index/index' })
        }).catch(() => {
          this.setData({ loading: false })
        })
      },
      fail: () => {
        this.setData({ loading: false })
        wx.showToast({ title: '微信登录失败', icon: 'none' })
      }
    })
  }
})
