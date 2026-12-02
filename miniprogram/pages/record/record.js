const api = require('../../utils/api')
const { todayStr } = require('../../utils/util')
const createVoice = require('../../utils/voice')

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
    editId: null,
    taskTypes: ['开发', '会议', '文档', '沟通', '测试', '学习', '其他'],
    taskTypeIndex: 0,
    form: {
      record_date: todayStr(),
      task_type: '开发',
      content: '',
      source: 'text'
    },
    recording: false,
    recognizing: false,
    voiceHint: '',
    saving: false
  },

  onLoad(options) {
    // 从首页带日期进入，或编辑已有记录
    if (options.date) {
      this.setData({ 'form.record_date': options.date })
    }
    if (options.id) {
      this.setData({ editId: options.id })
      api.get(`/api/records/${options.id}`).then((record) => {
        const idx = Math.max(0, this.data.taskTypes.indexOf(record.task_type))
        this.setData({
          taskTypeIndex: idx,
          form: {
            record_date: record.record_date,
            task_type: record.task_type,
            content: record.content,
            source: record.source
          }
        })
      }).catch(() => {})
    }

    // 语音输入（录音上传后端讯飞转写）
    this.voice = createVoice(this)
  },

  onDateChange(e) {
    this.setData({ 'form.record_date': e.detail.value })
  },

  onTypeChange(e) {
    const idx = Number(e.detail.value)
    this.setData({ taskTypeIndex: idx, 'form.task_type': this.data.taskTypes[idx] })
  },

  onContent(e) {
    this.setData({ 'form.content': e.detail.value })
  },

  tagClass(type) {
    return TAG_CLASS[type] || 'tag-other'
  },

  // ---------- 语音输入（录音上传后端，讯飞转写，无需插件） ----------
  toggleVoice() {
    this.voice.toggle()
  },

  onUnload() {
    if (this.voice) this.voice.dispose()
  },

  // ---------- 保存 ----------
  save() {
    const { form, editId } = this.data
    if (!form.content.trim()) {
      wx.showToast({ title: '请先输入或语音录入工作内容', icon: 'none' })
      return
    }
    this.setData({ saving: true })
    const body = {
      record_date: form.record_date,
      content: form.content.trim(),
      task_type: form.task_type,
      source: form.source
    }
    const req = editId
      ? api.put(`/api/records/${editId}`, body)
      : api.post('/api/records', body)
    req.then(() => {
      const uid = (wx.getStorageSync('userInfo') || {}).id || 'anon'
      wx.removeStorageSync('cache_records_' + uid + '_' + body.record_date)
      wx.showToast({ title: '已保存', icon: 'success' })
      setTimeout(() => wx.navigateBack(), 500)
    }).catch(() => {
      this.setData({ saving: false })
    })
  }
})
