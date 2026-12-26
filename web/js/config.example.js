/*
 * GPS Studio 网页版 —— 配置模板
 *
 * 1. 在高德开放平台（https://console.amap.com/）创建应用，添加「Web端 (JS API)」类型的 Key；
 * 2. 把本文件复制为同目录下的 config.js；
 * 3. 填入你的 JS API Key 与配套的安全密钥 (jscode)。
 *
 * 想显示境外（如马来西亚）街道级底图，需要该 Key 已开通「世界地图」权限；
 * 未配置 Key 时，网页版仍可用「坐标预览」查看轨迹。
 */
window.GPS_STUDIO_WEB = {
  amapKey: "请替换为你的高德 Web端 (JS API) Key",
  amapSecurityCode: "请替换为配套的安全密钥 jscode"
};
