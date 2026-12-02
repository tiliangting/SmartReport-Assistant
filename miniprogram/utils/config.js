// 后端服务地址配置
// 自动识别运行环境：开发者工具模拟器走 127.0.0.1，真机走局域网 IP
// ⚠️ 真机调试时：手机与电脑必须连接同一个 WiFi；换网络后需更新下面的 LAN_IP
const LAN_IP = '10.27.188.195'
const PORT = 8000

function detectBaseUrl() {
  try {
    const info = wx.getSystemInfoSync()
    // 开发者工具（Windows/Mac 模拟器）访问本机回环地址
    if (info.platform === 'devtools') {
      return `http://127.0.0.1:${PORT}`
    }
  } catch (e) {
    // 取不到系统信息时按真机处理
  }
  // 真机：手机通过 WLAN 访问电脑上的后端
  return `http://${LAN_IP}:${PORT}`
}

const BASE_URL = detectBaseUrl()

module.exports = { BASE_URL, LAN_IP }
