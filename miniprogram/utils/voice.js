// 语音输入公共逻辑：录音 -> 上传后端讯飞转写 -> 回填页面 form.content
const api = require('./api')

const RECORD_OPTS = {
  duration: 60000,
  sampleRate: 16000,
  numberOfChannels: 1,
  encodeBitRate: 48000,
  format: 'mp3'
}

function createVoice(page) {
  const recorder = wx.getRecorderManager()

  recorder.onStart(() => {
    page.setData({ recording: true, voiceHint: '' })
  })
  recorder.onError((res) => {
    page.setData({ recording: false, recognizing: false, voiceHint: '录音失败：' + (res.errMsg || '未知错误') })
  })
  recorder.onStop((res) => {
    page.setData({ recording: false })
    if (!res.tempFilePath) {
      page.setData({ voiceHint: '录音太短，请重试' })
      return
    }
    page.setData({ recognizing: true, voiceHint: '正在识别…' })
    const token = wx.getStorageSync('token') || ''
    wx.uploadFile({
      url: api.BASE_URL + '/api/records/recognize',
      filePath: res.tempFilePath,
      name: 'file',
      timeout: 30000,
      header: token ? { Authorization: 'Bearer ' + token } : {},
      success: (r) => {
        page.setData({ recognizing: false })
        let d = {}
        try { d = JSON.parse(r.data) } catch (e) { /* 非 JSON 响应 */ }
        if (r.statusCode !== 200) {
          page.setData({ voiceHint: (d && d.detail) || '识别失败，请重试' })
          return
        }
        if (d.text) {
          const merged = (page.data.form.content + d.text).trim()
          page.setData({ 'form.content': merged, 'form.source': 'voice' })
          page.setData({ voiceHint: '已识别 ' + d.text.length + ' 个字，可点击保存' })
        } else {
          page.setData({ voiceHint: '未识别到内容，请重试' })
        }
      },
      fail: () => {
        page.setData({ recognizing: false, voiceHint: '上传失败，请检查网络和后端服务' })
      }
    })
  })

  function doStart() {
    recorder.start(RECORD_OPTS)
  }

  return {
    toggle() {
      if (page.data.recognizing) return
      if (page.data.recording) {
        recorder.stop()
        return
      }
      wx.getSetting({
        success: (s) => {
          // 之前明确拒绝过麦克风权限时引导去设置页开启
          if (s.authSetting['scope.record'] === false) {
            wx.showModal({
              title: '需要麦克风权限',
              content: '语音输入需要使用麦克风，请在设置中开启后重试',
              confirmText: '去设置',
              success: (r) => { if (r.confirm) wx.openSetting() }
            })
            return
          }
          doStart()
        },
        fail: doStart
      })
    },
    dispose() {
      if (page.data.recording) recorder.stop()
    }
  }
}

module.exports = createVoice
