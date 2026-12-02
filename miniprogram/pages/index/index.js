const api = require('../../utils/api')
const { formatDate, parseDate, addDays, weekdayCN, todayStr } = require('../../utils/util')

const TAG_CLASS = {
  '开发': 'tag-dev',
  '会议': 'tag-meet',
  '文档': 'tag-doc',
  '沟通': 'tag-com',
  '测试': 'tag-test',
  '学习': 'tag-study',
  '其他': 'tag-other'
}

Page({
  data: {
    currentDate: todayStr(),
    dateText: '',
    weekday: '',
    isToday: true,
    records: []
  },

  onShow() {
    if (!wx.getStorageSync('token')) {
      wx.reLaunch({ url: '/pages/login/login' })
      return
    }
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 0 })
    }
    this.refresh()
  },

  onPullDownRefresh() {
    this.refresh().then(() => wx.stopPullDownRefresh()).catch(() => wx.stopPullDownRefresh())
  },

  cacheKey() {
    const uid = (wx.getStorageSync('userInfo') || {}).id || 'anon'
    return 'cache_records_' + uid + '_' + this.data.currentDate
  },

  refresh() {
    const d = parseDate(this.data.currentDate)
    this.setData({
      dateText: formatDate(d),
      weekday: weekdayCN(d),
      isToday: formatDate(d) === todayStr()
    })
    const key = this.cacheKey()
    const cached = wx.getStorageSync(key)
    if (Array.isArray(cached)) {
      this.setData({ records: cached })
    }
    return api.get('/api/records', { record_date: this.data.currentDate }).then((records) => {
      this.setData({ records })
      wx.setStorageSync(key, records)
    }).catch((err) => {
      // 请求失败时保留已有记录，不误判为“没有记录”；(api.js 已弹出错误提示)
      console.warn('加载记录失败', err)
    })
  },

  onDateChange(e) {
    this.setData({ currentDate: e.detail.value })
    this.refresh()
  },

  prevDay() {
    const d = addDays(parseDate(this.data.currentDate), -1)
    this.setData({ currentDate: formatDate(d) })
    this.refresh()
  },

  nextDay() {
    const d = addDays(parseDate(this.data.currentDate), 1)
    this.setData({ currentDate: formatDate(d) })
    this.refresh()
  },

  tagClass(type) {
    return TAG_CLASS[type] || 'tag-other'
  },

  goAdd() {
    wx.navigateTo({ url: `/pages/record/record?date=${this.data.currentDate}` })
  },

  editRecord(e) {
    wx.navigateTo({ url: '/pages/record/record?id=' + e.currentTarget.dataset.id })
  },

  deleteRecord(e) {
    const id = e.currentTarget.dataset.id
    wx.showModal({
      title: '删除记录',
      content: '确定删除这条工作记录吗？',
      confirmColor: '#E5484D',
      success: (res) => {
        if (res.confirm) {
            api.del(`/api/records/${id}`).then(() => {
              wx.removeStorageSync(this.cacheKey())
              wx.showToast({ title: '已删除', icon: 'success' })
              this.refresh()
            })
        }
      }
    })
  },

  goGenerate() {
    wx.navigateTo({ url: '/pages/generate/generate' })
  },

  goHistory() {
    wx.navigateTo({ url: '/pages/history/history' })
  },

  goStats() {
    wx.switchTab({ url: '/pages/stats/stats' })
  }
})
