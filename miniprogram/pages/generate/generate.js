const api = require('../../utils/api')
const { getMonday, formatDate, weekLabel } = require('../../utils/util')

Page({
  data: {
    weeks: [],       // 近 8 周的周一日期
    weekEnds: [],
    weekLabels: [],
    weekIndex: 0,
    templates: [],
    selectedTemplate: 'internet',
    recordCount: 0,
    checked: false,
    generating: false
  },

  onLoad() {
    this.buildWeeks()
    api.get('/api/templates').then((templates) => {
      this.setData({ templates })
    }).catch(() => {})
  },

  buildWeeks() {
    const today = new Date()
    const monday = getMonday(today)
    const weeks = []
    const weekEnds = []
    const weekLabels = []
    for (let i = 0; i < 8; i++) {
      const ws = new Date(monday)
      ws.setDate(ws.getDate() - i * 7)
      weeks.push(formatDate(ws))
      const we = new Date(ws)
      we.setDate(we.getDate() + 6)
      weekEnds.push(formatDate(we))
      weekLabels.push(`${weekLabel(ws)}`)
    }
    this.setData({ weeks, weekEnds, weekLabels })
    this.checkWeek(0)
  },

  onWeekChange(e) {
    const idx = Number(e.detail.value)
    this.setData({ weekIndex: idx })
    this.checkWeek(idx)
  },

  checkWeek(idx) {
    api.get(`/api/reports/check/${this.data.weeks[idx]}`).then((data) => {
      this.setData({ recordCount: data.record_count, checked: true })
    }).catch(() => {})
  },

  selectTemplate(e) {
    this.setData({ selectedTemplate: e.currentTarget.dataset.code })
  },

  generate() {
    if (this.data.generating) return
    if (this.data.recordCount === 0) {
      wx.showModal({
        title: '本周还没有工作记录',
        content: '周报将从工作记录中生成。是否先去添加记录？',
        confirmText: '去记录',
        cancelText: '仍要生成',
        success: (res) => {
          if (res.confirm) {
            wx.navigateTo({ url: '/pages/record/record' })
          } else {
            this.doGenerate()
          }
        }
      })
      return
    }
    this.doGenerate()
  },

  doGenerate() {
    this.setData({ generating: true })
    wx.showLoading({ title: 'AI 生成中…', mask: true })
    // LLM 生成通常 10~20 秒，单独放宽超时（默认接口 10 秒不够）
    api.post('/api/reports/generate', {
      week_start: this.data.weeks[this.data.weekIndex],
      template_code: this.data.selectedTemplate
    }, { timeout: 120000 }).then((report) => {
      wx.hideLoading()
      this.setData({ generating: false })
      if (!report || !report.id) {
        wx.showToast({ title: '生成结果异常，请重试', icon: 'none' })
        return
      }
      if (report.llm_error) {
        // AI 服务异常走了本地模板，明确告知用户，避免误以为 AI 生成
        wx.showModal({
          title: '已生成本地模板周报',
          content: `AI 服务暂时不可用（${report.llm_error.reason || '配置异常'}），本次使用本地模板生成。可在管理后台检查大模型配置后重新生成。`,
          confirmText: '查看周报',
          showCancel: false,
          success: () => wx.redirectTo({ url: `/pages/report/report?id=${report.id}` })
        })
      } else {
        wx.showToast({ title: '生成成功', icon: 'success' })
        setTimeout(() => {
          wx.redirectTo({ url: `/pages/report/report?id=${report.id}` })
        }, 500)
      }
    }).catch(() => {
      wx.hideLoading()
      this.setData({ generating: false })
    })
  }
})
