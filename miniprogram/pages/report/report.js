const api = require('../../utils/api')

// Markdown 轻量解析：标题 / 无序列表 / 有序列表 / 普通文本
function parseMarkdown(content) {
  const lines = (content || '').split('\n')
  const paras = []
  lines.forEach((line) => {
    const t = line.trim()
    if (!t) {
      paras.push({ type: 'empty' })
    } else if (t.startsWith('### ')) {
      paras.push({ type: 'h', text: t.slice(4) })
    } else if (t.startsWith('## ')) {
      paras.push({ type: 'h', text: t.slice(3) })
    } else if (t.startsWith('# ')) {
      paras.push({ type: 'h', text: t.slice(2) })
    } else if (/^[-*•]\s+/.test(t)) {
      paras.push({ type: 'li', text: t.replace(/^[-*•]\s+/, '') })
    } else if (/^\d+[.、)]\s*/.test(t)) {
      const num = t.match(/^\d+/)[0]
      paras.push({ type: 'num', num, text: t.replace(/^\d+[.、)]\s*/, '') })
    } else {
      paras.push({ type: 'text', text: t })
    }
  })
  return paras
}

Page({
  data: {
    reportId: null,
    report: null,
    templateName: '',
    paras: [],
    editing: false,
    editContent: '',
    exporting: false
  },

  onLoad(options) {
    this.setData({ reportId: options.id })
    this.load()
  },

  load() {
    api.get(`/api/reports/${this.data.reportId}`).then((report) => {
      this.setData({
        report,
        paras: parseMarkdown(report.content),
        editContent: report.content
      })
      api.get('/api/templates').then((templates) => {
        const t = templates.find((x) => x.code === report.template_code)
        this.setData({ templateName: t ? t.name : report.template_code })
      }).catch(() => {})
    }).catch(() => {})
  },

  startEdit() {
    this.setData({ editing: true, editContent: this.data.report.content })
  },

  cancelEdit() {
    this.setData({ editing: false })
  },

  onEditContent(e) {
    this.setData({ editContent: e.detail.value })
  },

  saveEdit() {
    if (!this.data.editContent.trim()) {
      wx.showToast({ title: '内容不能为空', icon: 'none' })
      return
    }
    api.put(`/api/reports/${this.data.reportId}`, { content: this.data.editContent }).then((report) => {
      this.setData({ report, paras: parseMarkdown(report.content), editing: false })
      wx.showToast({ title: '已保存', icon: 'success' })
    }).catch(() => {})
  },

  finalize() {
    wx.showModal({
      title: '确认定稿',
      content: '定稿后的周报将作为风格学习样本，帮助系统生成更符合你风格的周报',
      success: (res) => {
        if (res.confirm) {
          api.put(`/api/reports/${this.data.reportId}`, { status: 'final' }).then((report) => {
            this.setData({ report })
            wx.showToast({ title: '已定稿', icon: 'success' })
          }).catch(() => {})
        }
      }
    })
  },

  // ---------- Word 导出 ----------
  exportWord() {
    if (this.data.exporting) return
    // 首次导出前说明文档去向，避免用户以为下载到了手机文件夹
    if (!wx.getStorageSync('export_tip_seen')) {
      wx.showModal({
        title: '导出 Word 说明',
        content: '导出后会自动打开文档预览。请点右上角「···」保存到手机或转发。文档位于小程序内部目录，在手机文件管理器中找不到。',
        confirmText: '知道了',
        showCancel: false,
        success: () => {
          wx.setStorageSync('export_tip_seen', '1')
          this.doExportWord()
        }
      })
      return
    }
    this.doExportWord()
  },

  doExportWord() {
    if (this.data.exporting) return
    this.setData({ exporting: true })
    wx.showLoading({ title: '正在导出…', mask: true })

    // 用 downloadFile 直接落临时文件，避免 arraybuffer + writeFile 中转导致文档损坏
    wx.downloadFile({
      url: `${api.BASE_URL}/api/reports/${this.data.reportId}/export`,
      header: { Authorization: 'Bearer ' + wx.getStorageSync('token') },
      timeout: 30000,
      success: (res) => {
        wx.hideLoading()
        this.setData({ exporting: false })
        if (res.statusCode !== 200) {
          wx.showToast({ title: res.statusCode === 401 ? '登录已过期，请重新登录' : '导出失败，请重试', icon: 'none', duration: 2500 })
          return
        }
        wx.openDocument({
          filePath: res.tempFilePath,
          fileType: 'docx',
          showMenu: true,
          success: () => {
            wx.showToast({ title: '预览已打开，点右上角「···」保存', icon: 'none', duration: 3000 })
          },
          fail: (err) => {
            wx.showToast({ title: '文档打开失败，请重试', icon: 'none', duration: 2500 })
          }
        })
      },
      fail: (err) => {
        wx.hideLoading()
        this.setData({ exporting: false })
        const timedOut = err && err.errMsg && err.errMsg.indexOf('timeout') >= 0
        wx.showToast({ title: timedOut ? '导出超时，请重试' : '文档下载失败，请检查网络', icon: 'none', duration: 2500 })
      }
    })
  },

  copyContent() {
    wx.setClipboardData({
      data: `【${this.data.report.title}】\n${this.data.report.content}`,
      success: () => wx.showToast({ title: '已复制到剪贴板', icon: 'success' })
    })
  },

  deleteReport() {
    wx.showModal({
      title: '删除周报',
      content: '删除后不可恢复，确定删除？',
      confirmColor: '#d9534f',
      success: (res) => {
        if (res.confirm) {
          api.del(`/api/reports/${this.data.reportId}`).then(() => {
            wx.showToast({ title: '已删除', icon: 'success' })
            setTimeout(() => wx.navigateBack(), 500)
          }).catch(() => {})
        }
      }
    })
  },

  // 转发分享
  onShareAppMessage() {
    const r = this.data.report
    return {
      title: r ? r.title : '智能周报',
      path: `/pages/report/report?id=${this.data.reportId}`,
      imageUrl: ''
    }
  }
})
