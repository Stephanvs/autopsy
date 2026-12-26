const fragment = `
precision highp float;
uniform sampler2D engraving;
uniform float time;
varying vec2 uv;

float ink(vec2 p) { return texture2D(engraving,p).r; }
void main() {
  vec2 p = uv;
  float red = ink(p);
  vec2 dx = vec2(.003,0.);
  vec2 dy = dx.yx;
  // Treat the engraving as a relief map. Light catches the raised ink.
  vec2 slope = vec2(ink(p+dx)-ink(p-dx),ink(p+dy)-ink(p-dy));
  float bevel = max(0.,dot(slope,vec2(.65,.76)));
  float edge = max(0.,red - .25*(ink(p+4.*dx)+ink(p-4.*dx)+ink(p+4.*dy)+ink(p-4.*dy)));
  float glass = .46 + .25*smoothstep(.15,.55,length(p-.5));
  float wave = length((p-vec2(.45,.55))*vec2(1.,.85)) - (time-1.09)*.59;
  float pulse = exp(-85.*wave*wave);
  float reflection = pow(max(0.,sin(8.*p.x+5.*p.y+.4*sin(time*1.0472))),8.);
  float light = bevel*.92 + edge*.86 + red*(.19*reflection+.29*pulse);
  vec3 color = vec3(1.,.115,.085)*red*glass + vec3(1.,.43,.30)*light;
  gl_FragColor = vec4(color,min(1.,color.r));
}`;

export function illuminate(plate, heart) {
  const img = plate.querySelector("img");
  const canvas = document.createElement("canvas");
  const gl = canvas.getContext("webgl", { antialias: false, alpha: true });
  if (!gl) return;
  canvas.width = 900;
  canvas.height = 762;
  gl.viewport(0, 0, canvas.width, canvas.height);
  canvas.setAttribute("aria-hidden", "true");
  const program = gl.createProgram();
  function attach(type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  attach(
    gl.VERTEX_SHADER,
    `
    attribute vec2 position;
    varying vec2 uv;
    void main(){
      uv = position*vec2(.5,-.5)+.5;
      gl_Position=vec4(position,0.,1.);
    }`,
  );
  attach(gl.FRAGMENT_SHADER, fragment);
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(
    gl.ARRAY_BUFFER,
    new Float32Array([-1, -1, 3, -1, -1, 3]),
    gl.STATIC_DRAW,
  );
  const position = gl.getAttribLocation(program, "position");
  gl.enableVertexAttribArray(position);
  gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, heart);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  for (const axis of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T])
    gl.texParameteri(gl.TEXTURE_2D, axis, gl.CLAMP_TO_EDGE);
  const time = gl.getUniformLocation(program, "time");
  const trace = plate.querySelector(".trace");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let visible = false;
  let frame;
  function draw() {
    const elapsed = trace.getAnimations()[0]?.currentTime ?? 0;
    gl.uniform1f(time, (Math.max(0, elapsed - 1050) % 6000) / 1000);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    if (!reduced.matches) frame = requestAnimationFrame(draw);
  }
  function update() {
    cancelAnimationFrame(frame);
    const active =
      visible &&
      img.getAttribute("src") === "/heart.webp" &&
      !gl.isContextLost();
    plate.classList.toggle("lit", active);
    if (active) draw();
  }
  img.after(canvas);
  new MutationObserver(update).observe(img, {
    attributes: true,
    attributeFilter: ["src"],
  });
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  }).observe(plate);
  reduced.addEventListener("change", update);
  canvas.addEventListener("webglcontextlost", update);
  update();
}
