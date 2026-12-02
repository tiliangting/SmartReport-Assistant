const api = require('../../utils/api')

// 750rpx 恒等于屏宽，用 rpx 做坐标在任何机型上比例一致。
// 绘图区：left=48 top=20，size=582x236（卡片内容宽 646 = 750-24*2-28*2）
var PAD_L = 48
var PAD_T = 20
var PLOT_W = 582
var PLOT_H = 236

function r(n) { return Math.round(n * 10) / 10 }

function niceMax(n) {
  if (n <= 5) return 5
  if (n <= 10) return 10
  if (n <= 20) return 20
  if (n <= 30) return 30
  if (n <= 50) return 50
  return Math.ceil(n / 10) * 10
}

function shortDate(v) {
  return String(v == null ? '' : v).slice(5)
}

function makeGrid(maxV) {
  return [
    { y: r(PAD_T), label: String(maxV) },
    { y: r(PAD_T + PLOT_H / 2), label: String(Math.round(maxV / 2)) },
    { y: r(PAD_T + PLOT_H), label: '0' }
  ]
}

// 折线图：每条线段是一个绝对定位 + rotate 的 view，数据点为圆点，面积为 clip-path 多边形。
// 全部坐标在 JS 侧算好，WXML 只做纯绑定（不调用任何 JS 方法）。
function buildLine(list) {
  var arr = Array.isArray(list) ? list : []
  if (!arr.length) return { points: [], segments: [], area: '', grid: makeGrid(5) }
  var values = arr.map(function (x) { return Number(x && x.count) || 0 })
  var maxV = niceMax(Math.max.apply(null, [1].concat(values)))
  var step = arr.length > 1 ? PLOT_W / (arr.length - 1) : 0
  var points = arr.map(function (x, i) {
    return {
      x: r(PAD_L + (arr.length > 1 ? step * i : PLOT_W / 2)),
      y: r(PAD_T + PLOT_H * (1 - values[i] / maxV)),
      value: values[i],
      label: shortDate(x.date)
    }
  })
  var segments = []
  for (var i = 0; i < points.length - 1; i++) {
    var a = points[i]
    var b = points[i + 1]
    var dx = b.x - a.x
    var dy = b.y - a.y
    segments.push({
      x: a.x,
      y: a.y,
      len: r(Math.sqrt(dx * dx + dy * dy)),
      angle: r(Math.atan2(dy, dx) * 180 / Math.PI)
    })
  }
  // 面积百分比相对绘图区元素本身（left=PAD_L top=PAD_T size=PLOT_W x PLOT_H）
  var poly = points.map(function (p) {
    return r((p.x - PAD_L) / PLOT_W * 100) + '% ' + r((p.y - PAD_T) / PLOT_H * 100) + '%'
  })
  var area = 'polygon(0% 100%, ' + poly.join(', ') + ', 100% 100%)'
  return { points: points, segments: segments, area: area, grid: makeGrid(maxV) }
}

// 柱状图：近 8 周周报生成趋势
function buildBar(list) {
  var arr = Array.isArray(list) ? list : []
  if (!arr.length) return { bars: [], grid: makeGrid(5) }
  var values = arr.map(function (x) { return Number(x && x.count) || 0 })
  var maxV = niceMax(Math.max.apply(null, [1].concat(values)))
  var slot = PLOT_W / arr.length
  var barW = Math.min(40, slot * 0.46)
  var bars = arr.map(function (x, i) {
    var v = values[i]
    var h = Math.max(2, PLOT_H * v / maxV)
    return {
      x: r(PAD_L + slot * i + (slot - barW) / 2),
      y: r(PAD_T + PLOT_H - h),
      w: r(barW),
      h: r(h),
      value: v,
      label: shortDate(x.week_start)
    }
  })
  return { bars: bars, grid: makeGrid(maxV) }
}

Page({
  data: {
    data: null,
    maxTypeCount: 1,
    line: null,
    bar: null
  },

  onShow() {
    if (!wx.getStorageSync('token')) {
      wx.reLaunch({ url: '/pages/login/login' })
      return
    }
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 1 })
    }
    this.load()
  },

  onPullDownRefresh() {
    this.load().then(() => wx.stopPullDownRefresh()).catch(() => wx.stopPullDownRefresh())
  },

  load() {
    return api.get('/api/stats/dashboard').then((data) => {
      const dist = Array.isArray(data.task_type_distribution) ? data.task_type_distribution : []
      const maxTypeCount = Math.max(1, ...dist.map((x) => Number(x && x.count) || 0))
      this.setData({
        data: data,
        maxTypeCount: maxTypeCount,
        line: buildLine(data.daily_trend),
        bar: buildBar(data.weekly_trend)
      })
    }).catch(() => {})
  }
})
