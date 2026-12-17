//! Bits & Breath · "Still Talking" product photography.
//! Camera, lens, stage, hard surface models, lighting and materials are entirely procedural.
use fframes_three_d::*;
use std::{
    f32::consts::{FRAC_PI_2 as HALF, PI, TAU},
    path::Path,
};

type G = Geometry;
type M = Material;
const MONO: &[u8] = include_bytes!("../../../Brand/Fonts/GeistMono-variable.ttf");

#[derive(Copy, Clone, PartialEq)]
enum Layer {
    Rear,
    Head,
    Stand,
    All,
}

fn satin(col: u32, rough: f32) -> M {
    M::metal(col, rough)
}
fn enamel(col: u32) -> M {
    M::standard(col)
        .roughness(0.31)
        .metalness(0.16)
        .clearcoat(0.78)
}
fn gold() -> M {
    satin(0xf8c184, 0.235)
}
fn edge() -> M {
    satin(0xf8e4bf, 0.21)
}
fn gun() -> M {
    satin(0x5b514c, 0.27)
}
fn rubber() -> M {
    M::standard(0x1c1714).roughness(0.66)
}
fn lamp() -> M {
    M::standard(0xff8119).emissive(0xff7024, 3.9)
}
fn cyl(r: f32, h: f32) -> G {
    G::cylinder(r, r, h, 96)
}
fn round(w: f32, h: f32, d: f32, r: f32) -> G {
    G::rounded_box(w, h, d, r, 8)
}
fn spin(profile: &[(f32, f32)]) -> G {
    G::lathe(
        &profile.iter().map(|&(r, y)| vec2(r, y)).collect::<Vec<_>>(),
        180,
    )
}
// Mesh a filleted metal strip by revolving a bevelled cross-section.
fn strip(radius: f32, y: f32, h: f32, depth: f32, bevel: f32) -> G {
    let (r, lo, hi, b) = (
        radius,
        y - h * 0.5,
        y + h * 0.5,
        bevel.min(h * 0.49).min(depth * 0.5),
    );
    let mut p = vec![(r - depth, lo)];
    for (v, cy) in [(-HALF, lo + b), (0.0, hi - b)] {
        for i in 0..=5 {
            let a = v + HALF * (i as f32 / 5.);
            p.push((r - b + b * a.cos(), cy + b * a.sin()));
        }
    }
    p.push((r - depth, hi));
    spin(&p)
}
// The Bit grille has a racetrack section with a gently flattened front. Recompute
// tangents after deformation so the reflected softbox wraps cleanly around it.
fn section(mut g: G, n: f32, depth: f32) -> G {
    for (p, norm) in g.positions.iter_mut().zip(&mut g.normals) {
        let r = p.x.hypot(p.z);
        if r < 1e-6 {
            continue;
        }
        let (x, z) = (p.x / r, p.z / r);
        let f = (x.abs().powf(n) + z.abs().powf(n)).powf(-1. / n);
        p.x *= f;
        p.z *= depth * f;
        let xy = norm.x.hypot(norm.z) * norm.x.mul_add(x, norm.z * z).signum();
        let a = x.abs().powf(n - 1.) * x.signum() * f.powf(n - 1.);
        let b = z.abs().powf(n - 1.) * z.signum() * f.powf(n - 1.) / depth;
        *norm = vec3(a * xy, norm.y, b * xy).normalize_or_zero();
    }
    g.update_bounds();
    g
}
fn weave(bit: bool) -> M {
    // Woven opposing wires. The over-under pattern determines the surface normals
    // and the deep black voids between them remain visible even at macro scales.
    let wire = |u: f32, v: f32| {
        let x = (u + v) * 4.;
        let y = (u - v) * 4.;
        let a = (x * PI).sin();
        let b = (y * PI).sin();
        let over = (x * PI).cos() * (y * PI).cos();
        let wa = (1. - (a * 1.66).powi(2)).max(0.).sqrt();
        let wb = (1. - (b * 1.66).powi(2)).max(0.).sqrt();
        let h = (wa * (0.82 + 0.18 * over)).max(wb * (0.82 - 0.18 * over));
        (h, a, b)
    };
    let tex = Texture::from_fn(256, 256, |u, v| {
        let (h, _, _) = wire(u, v);
        let tint = if bit {
            Rgb::hex(0xb89778)
        } else {
            Rgb::hex(0xf9dda8)
        };
        tint * (0.003 + h * h * 0.81)
    })
    .repeat(23., if bit { 7. } else { 9. });
    let normal = Texture::from_fn_data(256, 256, false, |u, v| {
        let h = wire(u, v).0;
        let n = vec3(h - wire(u + 0.002, v).0, h - wire(u, v + 0.002).0, 0.08).normalize();
        [
            (128. + 126. * n.x) as u8,
            (128. + 126. * n.y) as u8,
            (128. + 126. * n.z) as u8,
            255,
        ]
    })
    .repeat(23., if bit { 7. } else { 9. });
    M::metal(0xffffff, 0.4)
        .map(tex)
        .normal_map(normal)
        .normal_scale(0.68)
}

struct Mic {
    scene: Scene,
    world: NodeId,
    bit: bool,
    keep: Layer,
}
impl Mic {
    fn new(bit: bool, keep: Layer) -> Self {
        let env = Environment::Studio(Studio {
            sky: Rgb::linear(0.20, 0.19, 0.18),
            horizon: Rgb::linear(0.19, 0.135, 0.086),
            ground: Rgb::linear(0.055, 0.033, 0.021),
            softboxes: vec![
                SoftBox::new(
                    vec3(-0.75, 0.59, 0.7),
                    46.,
                    48.,
                    Rgb::linear(4.8, 4.1, 3.35),
                ),
                SoftBox::new(vec3(-1., 0.2, 0.1), 6., 92., Rgb::linear(2.6, 2.2, 1.8)),
                SoftBox::new(vec3(0.8, 0.25, 0.18), 16., 98., Rgb::linear(6., 3.65, 1.88)),
                SoftBox::new(vec3(0.5, -0.6, 1.), 52., 3., Rgb::linear(2., 1.2, 0.68)),
                SoftBox::new(vec3(-0.88, 0.2, -1.), 19., 134., Rgb::linear(5.3, 4.3, 3.2)),
                SoftBox::new(vec3(0.22, 1., -0.75), 81., 30., Rgb::linear(5.4, 4.9, 4.3)),
                SoftBox::new(vec3(0.6, 0.25, -1.1), 11., 85., Rgb::linear(11., 4.8, 1.9)),
                SoftBox::new(
                    vec3(-0.3, 0.07, 1.),
                    8.,
                    114.,
                    Rgb::linear(0.32, 0.29, 0.21),
                ),
            ],
            intensity: 1.0,
            rotation: 0.0,
        });
        let mut scene = Scene::new().environment(env);
        scene.add(Node::light(
            Light::directional(0xffecd9, 2.25, vec3(-0.9, 1.1, 1.6)).with_shadow(Shadow {
                map_size: 2048,
                softness: 4.5,
                strength: 0.85,
                ..Default::default()
            }),
        ));
        scene.add(Node::light(Light::directional(
            0xffac65,
            1.95,
            vec3(1.2, 0.25, -1.1),
        )));
        scene.add(Node::light(Light::directional(
            0xfff8ef,
            1.0,
            vec3(0.15, 1.4, -0.7),
        )));
        let world = scene.add(Node::group().rotate_y(deg(if bit { 31. } else { -31. })));
        Self {
            scene,
            world,
            bit,
            keep,
        }
    }
    fn color(&self) -> M {
        enamel(if self.bit { 0x39231c } else { 0xffe8ba })
    }
    fn trim(&self) -> M {
        if self.bit { gold() } else { enamel(0x155345) }
    }
    fn steel(&self) -> M {
        if self.bit {
            satin(0xf8c698, 0.23)
        } else {
            satin(0xffebc9, 0.24)
        }
    }
    fn add(&mut self, g: G, m: M) {
        self.scene.add_to(self.world, Node::mesh(g, m));
    }
    fn text(&mut self, caption: &str, height: f32, y: f32, z: f32, m: M) {
        if let Ok(g) = G::text(MONO, caption, height, 0.003, 0.0004) {
            let center = g.bounds().center();
            self.add(g.translate(-center.x, y - center.y, z), m)
        }
    }
    fn capsule(&self, g: G) -> G {
        if self.bit {
            section(g, 3.4, 0.805)
        } else {
            section(g, 2.1, 0.92)
        }
    }
    fn band(&mut self, r: f32, y: f32, h: f32, d: f32, b: f32, m: M) {
        self.add(self.capsule(strip(r, y, h, d, b)), m)
    }
    fn body(&mut self, xy: &[(f32, f32)], m: M) {
        self.add(self.capsule(spin(xy)), m)
    }
    fn build(&mut self) {
        if matches!(self.keep, Layer::All | Layer::Head) {
            if self.bit {
                self.bit_head()
            } else {
                self.breath_head()
            }
        }
        if matches!(self.keep, Layer::All | Layer::Rear) {
            self.base();
            self.yoke(false)
        }
        if matches!(self.keep, Layer::All | Layer::Stand) {
            self.yoke(true)
        }
    }
    fn bit_head(&mut self) {
        // Rounded aluminium casting. Cap and foot curve into the dark bronze basket.
        self.body(
            &[
                (0., -0.993),
                (0.45, -0.993),
                (0.585, -0.969),
                (0.68, -0.923),
                (0.74, -0.87),
                (0.806, -0.79),
                (0.85, -0.699),
                (0.873, -0.594),
                (0.878, -0.456),
                (0.878, -0.128),
                (0.873, -0.075),
                (0.843, -0.051),
                (0.785, -0.044),
                (0., -0.044),
            ],
            self.color(),
        );
        self.body(
            &[
                (0.826, -0.093),
                (0.826, 1.293),
                (0.822, 1.354),
                (0.804, 1.444),
                (0.754, 1.553),
                (0.705, 1.60),
                (0.6, 1.649),
                (0.0, 1.649),
            ],
            weave(true),
        );
        self.body(
            &[
                (0., 1.50),
                (0.791, 1.50),
                (0.793, 1.534),
                (0.747, 1.602),
                (0.695, 1.657),
                (0.613, 1.719),
                (0.521, 1.761),
                (0.425, 1.788),
                (0.313, 1.802),
                (0., 1.804),
            ],
            self.color(),
        );
        self.band(0.804, 1.505, 0.04, 0.055, 0.009, gold());
        for i in 0..10 {
            let y = 0.036 + (i as f32) * 0.148;
            let r = 0.889 - ((y - 1.26).max(0.) * 0.32);
            self.band(r, y, 0.067, 0.088, 0.017, self.steel());
        }
        self.band(0.883, -0.085, 0.045, 0.055, 0.009, gold());
        self.band(0.881, -0.136, 0.021, 0.05, 0.006, lamp());
        self.band(0.882, -0.171, 0.018, 0.038, 0.005, gun());
        self.band(0.85, -0.714, 0.016, 0.06, 0.004, gold());
        // A raised, rounded central mounting rail runs under the label plate.
        self.add(
            round(0.187, 1.613, 0.112, 0.050).translate(0., 0.724, 0.689),
            self.steel(),
        );
        self.add(
            round(0.118, 1.496, 0.025, 0.012).translate(0., 0.728, 0.744),
            self.color(),
        );
        for s in [-1., 1.] {
            self.add(
                round(0.138, 1.55, 0.29, 0.064).translate(s * 0.835, 0.692, 0.),
                self.color(),
            );
            self.add(
                round(0.036, 1.4, 0.075, 0.017).translate(s * 0.902, 0.7, 0.),
                gold(),
            );
        }
        self.badge(-0.43, 0.705);
    }
    fn breath_head(&mut self) {
        self.body(
            &[
                (0., -1.012),
                (0.433, -1.012),
                (0.513, -0.992),
                (0.578, -0.962),
                (0.652, -0.911),
                (0.713, -0.839),
                (0.754, -0.747),
                (0.778, -0.643),
                (0.798, -0.425),
                (0.82, 0.04),
                (0.838, 0.439),
                (0.842, 0.50),
                (0.832, 0.518),
                (0., 0.518),
            ],
            self.color(),
        );
        let mut mesh = vec![(0.818, 0.505), (0.818, 1.032)];
        for i in 1..=40 {
            let a = i as f32 * HALF / 40.;
            mesh.push((0.818 * a.cos(), 1.032 + 0.752 * a.sin()));
        }
        self.body(&mesh, weave(false));
        for (y, h, r) in [
            (0.457, 0.046, 0.85),
            (0.557, 0.074, 0.86),
            (0.607, 0.017, 0.837),
        ] {
            self.band(r, y, h, 0.05, 0.01, edge());
        }
        self.band(0.845, 0.493, 0.024, 0.05, 0.006, lamp());
        self.band(0.847, 0.40, 0.067, 0.05, 0.01, self.trim());
        self.band(0.839, 0.36, 0.015, 0.04, 0.005, gold());
        for side in [-1., 1.] {
            let mut line = vec![vec3(0.826 * side, 0.566, 0.), vec3(0.826 * side, 1.032, 0.)];
            for i in 1..=48 {
                let a = i as f32 * HALF / 48.;
                line.push(vec3(side * 0.826 * a.cos(), 1.032 + 0.762 * a.sin(), 0.));
            }
            self.add(G::tube(&line, 0.04, 20), self.steel());
            self.add(
                G::tube(&line, 0.030, 20).translate(0., 0., 0.022),
                self.trim(),
            );
        }
        self.band(0.758, -0.765, 0.060, 0.063, 0.009, self.trim());
        self.band(0.781, -0.714, 0.022, 0.047, 0.006, gold());
        self.badge(-0.182, 0.749);
    }
    fn badge(&mut self, y: f32, z: f32) {
        let plaque = if self.bit {
            enamel(0x1c100c)
        } else {
            self.trim()
        };
        self.add(
            round(0.642, 0.397, 0.09, 0.044).translate(0., y, z - 0.038),
            edge(),
        );
        self.add(
            round(0.602, 0.355, 0.04, 0.02).translate(0., y, z - 0.002),
            plaque,
        );
        self.mark(y + 0.042, z + 0.023);
        self.text(
            if self.bit { "B I T" } else { "B R E A T H" },
            0.062,
            y - 0.102,
            z + 0.02,
            edge(),
        );
        for x in [-0.247, 0.247] {
            self.add(
                cyl(0.015, 0.011).rotate_x(HALF).translate(x, y, z + 0.024),
                gold(),
            );
            self.add(
                round(0.019, 0.004, 0.002, 0.0009)
                    .rotate_z(0.42)
                    .translate(x, y, z + 0.03),
                rubber(),
            );
        }
    }
    fn mark(&mut self, y: f32, z: f32) {
        for (u, v) in [
            (-0.128, 0.),
            (-0.089, -0.046),
            (-0.089, 0.),
            (-0.089, 0.046),
        ] {
            self.add(
                round(0.025, 0.025, 0.007, 0.003).translate(u, y + v, z),
                gold(),
            );
        }
        for off in [-0.046, 0., 0.046] {
            let mut path = vec![];
            for i in 0..=42 {
                let t = i as f32 / 42.;
                let peak = if t < 0.45 {
                    0.5 - 0.5 * (t * PI / 0.45).cos()
                } else {
                    0.5 + 0.5 * ((t - 0.45) * PI / 0.41).cos()
                };
                path.push(vec3(-0.052 + t * 0.19, y - 0.015 + off + 0.046 * peak, z));
            }
            self.add(G::tube(&path, 0.011, 12), edge());
        }
    }
    fn base(&mut self) {
        // Weighted foot, rolled edge and two-part telescoping column.
        self.add(cyl(1.139, 0.081).translate(0., -2.481, 0.), rubber());
        self.add(
            spin(&[
                (0., -2.455),
                (1.139, -2.455),
                (1.186, -2.445),
                (1.205, -2.411),
                (1.206, -2.369),
                (1.177, -2.319),
                (1.088, -2.269),
                (0.866, -2.21),
                (0.628, -2.18),
                (0., -2.17),
            ]),
            self.color(),
        );
        self.add(strip(1.212, -2.401, 0.026, 0.065, 0.008), edge());
        self.add(strip(1.196, -2.332, 0.018, 0.08, 0.004), self.trim());
        self.add(
            spin(&[
                (0.15, -2.216),
                (0.564, -2.219),
                (0.528, -2.161),
                (0.42, -2.133),
                (0.36, -2.095),
                (0.316, -2.057),
                (0.306, -1.992),
                (0.1, -1.992),
            ]),
            self.steel(),
        );
        self.add(strip(0.355, -2.047, 0.071, 0.048, 0.015), self.trim());
        self.add(cyl(0.264, 0.508).translate(0., -1.846, 0.), self.color());
        self.add(strip(0.287, -1.991, 0.038, 0.062, 0.013), self.steel());
        self.add(strip(0.286, -1.752, 0.036, 0.053, 0.009), edge());
        self.add(cyl(0.194, 0.401).translate(0., -1.557, 0.), self.steel());
        self.add(cyl(0.286, 0.097).translate(0., -1.672, 0.), gun());
        for k in 0..60 {
            let a = k as f32 * TAU / 60.;
            self.add(
                round(0.016, 0.068, 0.016, 0.006)
                    .translate(0., -1.671, 0.287)
                    .rotate_y(a),
                self.steel(),
            );
        }
        self.add(strip(0.295, -1.619, 0.026, 0.042, 0.006), self.steel());
        self.add(strip(0.228, -1.487, 0.051, 0.049, 0.01), gold());
        self.add(
            round(0.52, 0.116, 0.33, 0.055).translate(0., -1.422, 0.),
            self.color(),
        );
    }
    fn yoke(&mut self, near: bool) {
        let dir = if near == self.bit { -1. } else { 1. };
        let r = if self.bit { 1.103 } else { 1.061 };
        let y = -1.307;
        let shape = |w: f32, h: f32, bevel: f32| {
            let mut points = vec![vec2(-0.004, y - w)];
            let rad = 0.452;
            for i in 0..=32 {
                let a = i as f32 * HALF / 32.;
                points.push(vec2(
                    r - rad + (rad + w) * a.sin(),
                    y + rad - (rad + w) * a.cos(),
                ));
            }
            points.push(vec2(r + w, 0.065));
            for i in 0..=24 {
                let a = i as f32 * PI / 24.;
                points.push(vec2(r + w * a.cos(), 0.065 + w * a.sin()))
            }
            for i in (0..=32).rev() {
                let a = i as f32 * HALF / 32.;
                points.push(vec2(
                    r - rad + (rad - w) * a.sin(),
                    y + rad - (rad - w) * a.cos(),
                ));
            }
            points.push(vec2(-0.004, y + w));
            let shape = G::extrude_segments(&points, h, bevel, 6);
            if dir > 0. { shape } else { shape.rotate_y(PI) }
        };
        self.add(
            shape(0.102, 0.318, 0.040),
            if self.bit { self.color() } else { self.trim() },
        );
        self.add(
            shape(0.028, 0.019, 0.008).translate(0., 0., 0.158),
            self.steel(),
        );
        // Knurled trunnion, dielectric gasket and slotted locking knob.
        let pin = |radius: f32, width: f32, offset: f32| {
            cyl(radius, width)
                .rotate_z(HALF)
                .translate(dir * (r + offset), 0., 0.)
        };
        self.add(pin(0.216, 0.134, -0.196), gun());
        self.add(pin(0.183, 0.293, -0.169), edge());
        self.add(pin(0.246, 0.073, -0.123), rubber());
        self.add(pin(0.245, 0.086, 0.058), self.steel());
        self.add(pin(0.232, 0.039, 0.114), self.color());
        self.add(pin(0.175, 0.064, 0.158), self.steel());
        self.add(pin(0.139, 0.016, 0.197), gun());
        self.add(pin(0.112, 0.02, 0.212), gold());
        self.add(pin(0.078, 0.013, 0.227), self.color());
        self.add(
            round(0.008, 0.092, 0.016, 0.003)
                .rotate_x(0.67)
                .translate(dir * (r + 0.236), 0., 0.),
            edge(),
        );
        let grips = (0..48).map(|i| {
            let a = TAU * i as f32 / 48.;
            round(0.050, 0.013, 0.017, 0.005)
                .translate(dir * (r + 0.157), 0.175, 0.)
                .rotate_x(a)
        });
        self.add(G::merge(grips), edge());
    }
}
fn shoot(bit: bool, layer: Layer, width: u32, target: &Path) {
    let height = width * 4 / 3;
    let mut mic = Mic::new(bit, layer);
    mic.build();
    let elev = 7.0;
    let camera =
        Camera::orthographic(5.).orbit(vec3(0., -0.4 / deg(elev).cos(), 0.), 10., 0., elev);
    let renderer = Renderer::new(width, height)
        .cpu()
        .exposure(1.12)
        .bloom(Bloom {
            strength: 0.10,
            radius: 0.2,
            threshold: 1.9,
        });
    let photo = renderer
        .render_pixels(&mic.scene, &camera)
        .to_straight_rgba();
    image::save_buffer(target, &photo, width, height, image::ColorType::Rgba8).unwrap();
    let light = mic.scene.local_to_world(
        mic.world,
        if bit {
            vec3(0., -0.136, 0.708)
        } else {
            vec3(0., 0.493, 0.773)
        },
    );
    println!(
        "{} — pilot light {:?}, pivot {:?}",
        target.display(),
        camera.project(light, width as f32, height as f32),
        camera.project(vec3(0., 0., 0.), width as f32, height as f32)
    );
}
fn main() {
    let mut args = std::env::args().skip(1);
    let dest = args.next().unwrap_or_else(|| "art".into());
    let dir = Path::new(&dest);
    std::fs::create_dir_all(dir).unwrap();
    let width = args
        .next()
        .map(|n| n.parse::<u32>().unwrap())
        .unwrap_or(1800);
    let full = args.next().as_deref() == Some("preview");
    for (bit, name) in [(true, "bit"), (false, "breath")] {
        if full {
            shoot(bit, Layer::All, width, &dir.join(format!("{name}.png")));
        } else {
            for (plate, suffix) in [
                (Layer::Rear, "rear"),
                (Layer::Head, "head"),
                (Layer::Stand, "stand"),
            ] {
                shoot(bit, plate, width, &dir.join(format!("{name}-{suffix}.png")));
            }
        }
    }
}
