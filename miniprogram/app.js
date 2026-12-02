App({
  globalData: {
    userInfo: null
  },
  onLaunch() {
    // 恢复登录态
    const token = wx.getStorageSync('token')
    const userInfo = wx.getStorageSync('userInfo')
    if (token && userInfo) {
      this.globalData.userInfo = userInfo
    }
  }
})
