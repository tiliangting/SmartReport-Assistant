const api = require('../../utils/api')

Page({
  data: {
    keyword: '',
    items: [],
    total: 0,
    page: 1,
    pageSize: 10,
    loaded: false
  },

  onShow() {
    this.setData({ page: 1, items: [], loaded: false })
    this.fetch()
  },

  onReachBottom() {
    if (this.data.items.length < this.data.total) {
      this.setData({ page: this.data.page + 1 })
      this.fetch(true)
    }
  },

  onKeyword(e) {
    this.setData({ keyword: e.detail.value })
  },

  doSearch() {
    this.setData({ page: 1, items: [], loaded: false })
    this.fetch()
  },

  fetch(append) {
    api.get('/api/reports', {
      keyword: this.data.keyword.trim(),
      page: this.data.page,
      page_size: this.data.pageSize
    }).then((data) => {
      // WXML 不能调用 .slice()，预览文案在这里预处理好
      const list = (data.items || []).map((it) => {
        const content = it.content || ''
        return Object.assign({}, it, {
          preview: content.length > 60 ? content.slice(0, 60) + '…' : content
        })
      })
      this.setData({
        items: append ? this.data.items.concat(list) : list,
        total: data.total,
        loaded: true
      })
    }).catch(() => {
      this.setData({ loaded: true })
    })
  },

  openReport(e) {
    wx.navigateTo({ url: `/pages/report/report?id=${e.currentTarget.dataset.id}` })
  }
})
