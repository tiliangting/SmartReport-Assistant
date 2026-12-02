Component({
  data: {
    selected: 0,
    list: [
      {
        pagePath: '/pages/index/index',
        text: '记录',
        key: 'record'
      },
      {
        pagePath: '/pages/stats/stats',
        text: '看板',
        key: 'stats'
      },
      {
        pagePath: '/pages/profile/profile',
        text: '我的',
        key: 'profile'
      }
    ]
  },

  methods: {
    switchTab(e) {
      const { path, index } = e.currentTarget.dataset
      if (index === this.data.selected) return
      wx.switchTab({ url: path })
      this.setData({ selected: index })
    }
  }
})
