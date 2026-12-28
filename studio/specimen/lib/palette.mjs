// 墨与彩。每个颜色都是 [昼, 夜] 一对：昼是暖棕墨刻在奶白纸上，夜是浅金的线刻在檀黑的纸上。
// 颜色写 #RRGGBB，或带透明度的 #RRGGBBAA。

/** a: 0–1 的透明度，拼成 #RRGGBBAA */
export function alpha(hex, a) {
  return hex.slice(0, 7) + Math.round(Math.max(0, Math.min(1, a)) * 255).toString(16).padStart(2, "0");
}

export const INK = {
  /** 主刻线：轮廓、排线 */
  line: ["#2B2119", "#E8DCC0"],
  /** 浅一档：远处的边、次要的纹 */
  line2: ["#4A3D30", "#CBBE9F"],
  /** 再浅一档：纸上的影子 */
  line3: ["#7A6B5C", "#988C72"],
  /** 纸 */
  paper: ["#FFFDF9", "#18130E"],
};

/** 淡彩：昼按正片叠底（像水彩铺在纸上），夜按正常叠 */
export function wash(day, night, aDay = 0.55, aNight = 0.7) {
  return { c: [alpha(day, aDay), alpha(night, aNight)], m: ["multiply", "normal"] };
}

/** 光：滤色叠上去，亮处更亮 */
export function glow(day, night, aDay = 0.5, aNight = 0.55) {
  return { c: [alpha(day, aDay), alpha(night, aNight)], m: ["screen", "screen"] };
}

/** 一个颜色按比例压暗，配夜里那一半用：night("#D2A443") */
export function night(hex, k = 0.46) {
  return "#" + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * k).toString(16).padStart(2, "0")).join("");
}
