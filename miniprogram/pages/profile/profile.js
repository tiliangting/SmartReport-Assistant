const api = require('../../utils/api')

Page({
  data: {
    userInfo: {},
    avatarChar: '周',
    style: {
      detail_level: 'standard',
      tone: 'professional',
      custom_terms: ''
    },
    savingStyle: false
  },

  onShow() {
    if (!wx.getStorageSync('token')) {
      wx.reLaunch({ url: '/pages/login/login' })
      return
    }
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 2 })
    }
    const userInfo = wx.getStorageSync('userInfo') || {}
    const nickname = userInfo.nickname || '微信用户'
    this.setData({ userInfo, avatarChar: nickname.charAt(0) })
    this.loadStyle()
  },

  loadStyle() {
    api.get('/api/users/me/style').then((style) => {
      this.setData({
        style: {
          detail_level: style.detail_level || 'standard',
          tone: style.tone || 'professional',
          custom_terms: style.custom_terms || ''
        }
      })
    }).catch(() => {})
  },

  pickOption(e) {
    const { key, val } = e.currentTarget.dataset
    this.setData({ [`style.${key}`]: val })
  },

  onTerms(e) {
    this.setData({ 'style.custom_terms': e.detail.value })
  },

  saveStyle() {
    this.setData({ savingStyle: true })
    api.put('/api/users/me/style', this.data.style).then(() => {
      this.setData({ savingStyle: false })
      wx.showToast({ title: '已保存', icon: 'success' })
    }).catch(() => {
      this.setData({ savingStyle: false })
    })
  },

  goHistory() {
    wx.navigateTo({ url: '/pages/history/history' })
  },

  goGenerate() {
    wx.navigateTo({ url: '/pages/generate/generate' })
  },

  logout() {
    wx.showModal({
      title: '退出登录',
      content: '确定退出当前账号？',
      success: (res) => {
        if (res.confirm) {
          wx.removeStorageSync('token')
          wx.removeStorageSync('userInfo')
          getApp().globalData.userInfo = null
          wx.reLaunch({ url: '/pages/login/login' })
        }
      }
    })
  }
})
