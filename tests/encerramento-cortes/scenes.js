globalThis.createOutroDiagram = function createOutroDiagram(host) {
  const { BufferGeometry, Group, Line, LineBasicMaterial, OrthographicCamera,
    Scene, SVGRenderer, Vector3 } = globalThis.ThreeDrawing;
  const width = 160;
  const height = 62;
  const camera = new OrthographicCamera(-width / 2, width / 2, height / 2, -height / 2, 1, 200);
  camera.position.z = 100;
  const scene = new Scene();
  const renderer = new SVGRenderer();
  renderer.setSize(width, height);
  renderer.setPrecision(1);
  renderer.domElement.setAttribute('aria-hidden', 'true');
  host.append(renderer.domElement);

  const muted = '#647697';
  const ink = '#a4b9ff';
  const point = (x, y) => new Vector3(x, y, 0);

  function drawSegment(group, start, end, color) {
    const vector = new Vector3();
    const geometry = new BufferGeometry().setFromPoints([start, end]);
    const positions = geometry.getAttribute('position');
    const line = new Line(geometry, new LineBasicMaterial({ color, linewidth: 1.15 }));
    line.frustumCulled = false;
    group.add(line);
    return progress => {
      line.visible = progress > 0;
      vector.lerpVectors(start, end, progress);
      positions.setXYZ(1, vector.x, vector.y, vector.z);
    };
  }

  function drawPath(group, coordinates, color) {
    const nodes = coordinates.map(([x, y]) => point(x, y));
    const segments = nodes.slice(1).map((end, index) => drawSegment(group, nodes[index], end, color));
    return progress => {
      for (const [index, segment] of segments.entries()) {
        segment(Math.max(0, Math.min(1, progress * segments.length - index)));
      }
    };
  }

  function subgroup(group) {
    const child = new Group();
    group.add(child);
    return child;
  }

  function meeting(group) {
    const left = subgroup(group);
    const right = subgroup(group);
    const diamond = drawPath(group, [[-7, 0], [0, 7], [7, 0], [0, -7], [-7, 0]], ink);
    drawPath(left, [[-59, 0], [-14, 0], [-14, 9]], muted)(1);
    drawPath(right, [[59, 0], [14, 0], [14, -9]], muted)(1);
    return progress => {
      left.position.x = -20 * (1 - progress);
      right.position.x = 20 * (1 - progress);
      diamond(Math.max(0, (progress - .38) / .62));
    };
  }

  function steps(group) {
    drawPath(group, [[-57, -22], [57, -22]], muted)(1);
    const trace = drawPath(group, [[-51, -14], [-21, -14], [-21, -3], [8, -3], [8, 8], [39, 8], [39, 18], [55, 18]], ink);
    const cap = drawPath(group, [[55, 22], [59, 18], [55, 14], [51, 18], [55, 22]], muted);
    return progress => {
      trace(Math.min(1, progress / .89));
      cap(Math.max(0, (progress - .89) / .11));
    };
  }

  function foundation(group) {
    const base = drawPath(group, [[-61, -12], [61, -12]], ink);
    const roof = drawPath(group, [[-37, -12], [-37, 5], [-8, 23], [22, 5], [22, -12]], ink);
    const depth = drawPath(group, [[-8, 23], [17, 23], [46, 5], [46, -12], [22, -12]], muted);
    const joints = [-48, -32, -16, 0, 16, 32, 48].map(x =>
      drawPath(group, [[x, -23], [x + 8, -16]], muted));
    return progress => {
      base(Math.min(1, progress * 2.5));
      roof(Math.max(0, Math.min(1, (progress - .2) / .53)));
      depth(Math.max(0, (progress - .45) / .55));
      for (const joint of joints) joint(Math.max(0, (progress - .6) / .4));
    };
  }

  const figures = Object.entries({ meeting, steps, foundation }).map(([name, make]) => {
    const group = subgroup(scene);
    return { name, group, update: make(group) };
  });
  let lastName, lastProgress;

  return (name, progress) => {
    if (name === lastName && progress === lastProgress) return;
    lastName = name;
    lastProgress = progress;
    for (const figure of figures) {
      figure.group.visible = figure.name === name;
      if (figure.group.visible) figure.update(progress);
    }
    renderer.render(scene, camera);
    renderer.domElement.style.backgroundColor = 'transparent';
  };
};
