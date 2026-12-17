// Original procedural recording booth. Bake the static light transport once.
// Write linear-light approximations as sRGB PPM for lossless handoff to ffmpeg.
use std::io::{self, BufWriter, Write};
type RGB = [f32; 3];
fn add(a: RGB, b: RGB, t: f32) -> RGB {
    [a[0] + b[0] * t, a[1] + b[1] * t, a[2] + b[2] * t]
}
fn mul(a: RGB, t: f32) -> RGB {
    [a[0] * t, a[1] * t, a[2] * t]
}
fn mix(a: RGB, b: RGB, t: f32) -> RGB {
    add(mul(a, 1. - t), b, t)
}
fn sat(f: f32) -> f32 {
    f.clamp(0., 1.)
}
fn smooth(t: f32) -> f32 {
    let x = sat(t);
    x * x * (3. - 2. * x)
}
fn hash(x: i32, y: i32) -> f32 {
    let mut u = (x as u32).wrapping_mul(614413) ^ (y as u32).wrapping_mul(771931);
    u = (u ^ (u >> 13)).wrapping_mul(0x7feb352d);
    u = (u ^ (u >> 16)).wrapping_mul(0x846ca68b);
    (u ^ (u >> 16)) as f32 / 4294967295.
}
fn noise(x: f32, y: f32) -> f32 {
    let i = x.floor() as i32;
    let j = y.floor() as i32;
    let u = smooth(x - x.floor());
    let v = smooth(y - y.floor());
    let f = |j| hash(i, j) * (1. - u) + hash(i + 1, j) * u;
    f(j) * (1. - v) + f(j + 1) * v
}
fn gauss(x: f32, y: f32) -> f32 {
    (-x * x - y * y).exp()
}
fn booth(x: f32, y: f32) -> RGB {
    let v = y + 0.025 * x * x;
    let xi = (x * 32.).floor() as i32;
    let phase = (x * 32.).rem_euclid(1.);
    let wood = hash(xi, 2) * 0.48 + 0.55;
    let bevel = if phase < 0.165 {
        0.08
    } else if phase < 0.21 {
        0.36
    } else if phase < 0.91 {
        0.96
    } else {
        1.60
    };
    let mut a = add([15., 12., 13.], [83., 45., 19.], wood * bevel);
    let lamp = gauss((x + 0.43 + 0.12 * v) / 0.38, (v - 0.29) / 0.68);
    a = mul(
        a,
        0.22 + lamp * 1.48 + 0.35 * gauss((x - 0.56) / 0.23, (v - 0.56) / 0.36),
    );
    if x.abs() < 0.318 {
        let b = (x * 93.).rem_euclid(1.);
        a = mul(
            [19., 30., 28.],
            (0.89 + b * 0.14) * (0.5 + 0.63 * gauss(x / 0.4, (y - 0.2) / 0.5)),
        );
        a = add(a, [83., 38., 13.], 0.6 * gauss(x / 0.31, y / 0.34));
    }
    if x > 0.349 {
        a = mix(a, [9., 51., 48.], 0.44);
    }
    a = add(
        a,
        [21., 79., 73.],
        gauss((x - 0.59 - v * 0.09) / 0.29, (v - 0.18) / 0.41),
    );
    // Recessed strips, shadow gaps, out-of-focus amber practicals.
    for (s, light) in [
        (-0.336, [255., 125., 43.]),
        (0.336, [255., 172., 90.]),
        (-0.838, [255., 163., 65.]),
        (0.838, [80., 223., 188.]),
    ] {
        let dx = (x - s).abs();
        if dx < 0.015 {
            a = [17., 11., 10.];
        }
        let g = smooth((0.95 - v) * 5.) * (0.65 + 0.35 * gauss(0., (v - 0.26) * 3.));
        a = add(
            a,
            light,
            (1.5 * gauss(dx / 0.003, 0.)
                + 0.49 * gauss(dx / 0.017, 0.)
                + 0.15 * gauss(dx / 0.079, 0.))
                * g,
        );
    }
    if y > 0.59 {
        let sy = (y - 0.59) / 0.41;
        let cut = smooth(sy * 18.);
        let k = (x * 10.).floor() as i32;
        let u = (x * 10.).rem_euclid(1.);
        let row = (sy * 3.5).floor() as i32;
        let f = (sy * 3.5).fract();
        let mut panel = mul([24., 22., 22.], 0.62 + hash(k, row) * 0.44);
        if u < 0.012 || f < 0.06 {
            panel = [5., 5., 5.];
        }
        if f > 0.92 {
            panel = [40., 37., 32.];
        }
        if hash(k, row) > 0.69 && f < 0.71 && f > 0.23 && u > 0.10 && u < 0.9 {
            panel = mul(
                [240., 131., 45.],
                (0.45 + 0.33 * hash(k, row)) * (1. - 1.4 * (u - 0.5).abs()),
            );
        } else {
            for z in 0..4 {
                let g = hash(k * 14 + z, row);
                let dot = gauss((u - 0.185 - z as f32 * 0.2) / 0.040, (f - 0.29) / 0.089);
                let hue = if g > 0.35 {
                    [255., 88., 21.]
                } else {
                    [77., 247., 174.]
                };
                panel = add(panel, hue, dot * 1.45 * sat((g - 0.19) * 10.));
            }
            let r = (((u - 0.31) * 2.15).powi(2) + (f - 0.67).powi(2)).sqrt();
            if r < 0.15 {
                panel = if r > 0.116 {
                    [71., 62., 55.]
                } else {
                    [8., 8., 9.]
                };
            }
        }
        a = mix(a, panel, cut);
    }
    a = add(
        a,
        [78., 32., 7.],
        gauss((x + 0.32) / 0.16, (v - 0.05) / 0.24),
    );
    mul(a, (0.86 - 0.27 * x * x - 0.23 * y * y).max(0.23))
}
fn walnut(x: f32, y: f32) -> RGB {
    let sx = x / (1. + 0.28 * y);
    let sy = (1. + y * 0.5).ln() * 2.4;
    let w = noise(sx * 3., sy * 24.) + 0.3 * noise(sx * 18., sy * 102.);
    let wave = sy * 270. + w * 3. + 0.37 * (sx * 18.).sin() + noise(sx * 6., sy * 4.) * 12.;
    let grain = (0.35 + 0.65 * noise(sx * 32., sy * 390.)) * wave.sin();
    let blend = 0.95 + 0.10 * grain + 0.26 * w + 0.095 * noise(sx * 146., sy * 870.);
    let mut color = mul([77., 38., 23.], blend);
    color = add(
        color,
        [132., 65., 21.],
        gauss((x + 0.44) / 0.34, (y + 0.05) / 0.78),
    );
    color = add(
        color,
        [35., 72., 56.],
        gauss((x - 0.5) / 0.34, (y - 0.025) / 0.59),
    );
    color = add(
        color,
        [255., 154., 72.],
        (gauss((sx + 0.338) / 0.08, y / 0.34) + gauss((sx - 0.336) / 0.06, y / 0.31))
            * (0.42 + 0.14 * grain),
    );
    color = mul(
        color,
        (0.75 + 0.35 * gauss(x / 0.78, y / 0.8)) * (1. - smooth((y - 0.05) * 1.01) * 0.82),
    );
    if y < 0.007 {
        color = mul(color, 0.38);
    }
    color
}
fn main() {
    let table = std::env::args().nth(1).as_deref() == Some("desk");
    let (w, h) = (4800, if table { 1032 } else { 1824 });
    let mut writer = BufWriter::new(io::stdout().lock());
    write!(writer, "P6\n{} {}\n255\n", w, h).unwrap();
    for j in 0..h {
        for i in 0..w {
            let (x, y) = (i as f32 * 2. / w as f32 - 1., j as f32 / h as f32);
            let value = if table { walnut(x, y) } else { booth(x, y) };
            writer
                .write_all(&value.map(|c| (c.clamp(0., 255.) + 0.5) as u8))
                .unwrap();
        }
    }
}
