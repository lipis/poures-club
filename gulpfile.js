const gulp = require('gulp');

const server = require('browser-sync').create();

const del = require('del');
const uglify = require('gulp-uglify-es').default;
const usage = require('gulp-help-doc');
const yargs = require('yargs-parser');
const yarn = require('gulp-yarn');

const config = require('./gulp/config');
const paths = require('./gulp/paths');
const util = require('./gulp/util');

gulp.task('help', () => {
  return usage(gulp);
});

// eslint-disable-next-line
const $ = require('gulp-load-plugins')();

/*** Script ***/

is_coffee = function (file) {
  return file.path.indexOf('.coffee') > 0;
};

gulp.task('script', () => {
  return gulp
    .src(config.script)
    .pipe(
      $.plumber({
        errorHandler: util.onError,
      }),
    )
    .pipe($.if(is_coffee, $.coffee()))
    .pipe($.concat('script.js'))
    .pipe(
      $.babel({
        presets: ['@babel/env'],
      }),
    )
    .pipe(uglify())
    .pipe(
      $.size({
        title: 'Minified scripts',
      }),
    )
    .pipe(gulp.dest(`${paths.static.min}/script`));
});

gulp.task('script:dev', () => {
  return gulp
    .src(config.script)
    .pipe(
      $.plumber({
        errorHandler: util.onError,
      }),
    )
    .pipe($.sourcemaps.init())
    .pipe($.if(is_coffee, $.coffee()))
    .pipe($.concat('script.js'))
    .pipe($.sourcemaps.write())
    .pipe(gulp.dest(`${paths.static.dev}/script`));
});

/*** Style ***/

// Bootswatch imports Google Fonts at build time; the theme uses system fonts,
// and a fetch timeout in CI used to drop style.css from a deploy. Strip it.
const noWebFont = {
  install(less, pluginManager) {
    pluginManager.addPreProcessor({
      process: src => src.replace(/@import url\("@\{web-font-path\}"\);/g, ''),
    });
  },
};

gulp.task('style', () => {
  return gulp
    .src(config.style)
    .pipe(
      $.plumber({
        errorHandler: util.onError,
      }),
    )
    .pipe($.less({plugins: [noWebFont]}))
    .pipe(
      $.cssnano({
        discardComments: {
          removeAll: true,
        },
        zindex: false,
      }),
    )
    .pipe(
      $.size({
        title: 'Minified styles',
      }),
    )
    .pipe(gulp.dest(`${paths.static.min}/style`));
});

gulp.task('style:dev', () => {
  return gulp
    .src(config.style)
    .pipe(
      $.plumber({
        errorHandler: util.onError,
      }),
    )
    .pipe($.sourcemaps.init())
    .pipe($.less({plugins: [noWebFont]}))
    .pipe(
      $.autoprefixer({
        map: true,
      }),
    )
    .pipe($.sourcemaps.write())
    .pipe(gulp.dest(`${paths.static.dev}/style`))
    .pipe(server.stream());
});

/*** Ext ***/

gulp.task('ext', () => {
  return gulp
    .src(config.ext)
    .pipe(
      $.plumber({
        errorHandler: util.onError,
      }),
    )
    .pipe($.concat('ext.js'))
    .pipe(uglify())
    .pipe(
      $.size({
        title: 'Minified ext libs',
      }),
    )
    .pipe(gulp.dest(`${paths.static.min}/script`));
});

gulp.task('ext:dev', () => {
  return gulp
    .src(config.ext)
    .pipe(
      $.plumber({
        errorHandler: util.onError,
      }),
    )
    .pipe($.sourcemaps.init())
    .pipe($.concat('ext.js'))
    .pipe($.sourcemaps.write())
    .pipe(gulp.dest(`${paths.static.dev}/script`));
});

gulp.task('pip', () => {
  return gulp.src('run.py').pipe(
    $.start([
      {
        cmd: 'python3 run.py -d',
        match: /run.py$/,
      },
    ]),
  );
});

// Front-end libraries used to come from bower (registry.bower.io). They now
// come from npm (package.json "dependencies") and are copied into static/ext
// with the same layout, so the LESS imports and script paths stay the same.
const FONT_SUBSETS = ['greek', 'latin', 'latin-ext'];
const EXT_FILES = {
  // Self-hosted web fonts (typography.less): only the Greek and Latin cuts.
  '@fontsource-variable/inter': FONT_SUBSETS.map(
    (subset) => `files/inter-${subset}-opsz-normal.woff2`,
  ),
  '@fontsource-variable/manrope': FONT_SUBSETS.map(
    (subset) => `files/manrope-${subset}-wght-normal.woff2`,
  ),
  bootstrap: ['less/**', 'fonts/*', 'js/*'],
  'bootstrap-icons': ['font/bootstrap-icons.css', 'font/fonts/*'],
  bootswatch: ['**/*.less'],
  jquery: ['dist/jquery.js'],
  moment: ['moment.js'],
  'flag-icons': ['gb', 'gr', 'cy', 'dk', 'de', 'ch'].map((c) => `flags/4x3/${c}.svg`),
};

gulp.task('copy_bower_files', () => {
  const globs = [];
  Object.keys(EXT_FILES).forEach((name) => {
    EXT_FILES[name].forEach((pattern) => {
      globs.push(`${paths.dep.node_modules}/${name}/${pattern}`);
    });
  });
  return gulp
    .src(globs, {base: paths.dep.node_modules, encoding: false})
    .pipe(fixBootswatchWebFont())
    .pipe(fixBootstrapIconsFontPath())
    .pipe(gulp.dest(paths.static.ext));
});

// bootstrap-icons.css points at ./fonts/, relative to itself. It is imported
// into style.css, which lives elsewhere, so make the font URLs absolute.
function fixBootstrapIconsFontPath() {
  const {Transform} = require('stream');
  return new Transform({
    objectMode: true,
    transform(file, encoding, callback) {
      if (file.isBuffer() && /bootstrap-icons\.css$/.test(file.path)) {
        const css = file.contents
          .toString()
          .replace(
            /url\("\.\/fonts\//g,
            'url("/p/ext/bootstrap-icons/font/fonts/',
          );
        file.contents = Buffer.from(css);
      }
      callback(null, file);
    },
  });
}

// bootswatch 3.4.1 on npm imports its web font (Source Sans Pro from Google
// Fonts) through a mixin that LESS 3 rejects. We self-host our own fonts
// (typography.less), so drop that import altogether.
function fixBootswatchWebFont() {
  const {Transform} = require('stream');
  return new Transform({
    objectMode: true,
    transform(file, encoding, callback) {
      if (
        file.isBuffer() &&
        /bootswatch[\\/].*bootswatch\.less$/.test(file.path)
      ) {
        const less = file.contents
          .toString()
          .replace(
            /\.web-font\(@path\) \{[\s\S]*?\n\}\s*\.web-font\(@web-font-path\);/,
            '',
          );
        file.contents = Buffer.from(less);
      }
      callback(null, file);
    },
  });
}

gulp.task('init', gulp.parallel('pip', 'copy_bower_files'));

gulp.task(
  'browserSync',
  (python_run = () => {
    server.init({
      notify: false,
      proxy: `${config.host}:${config.port}`,
    });
  }),
);

gulp.task(
  'prerun',
  gulp.series('init', gulp.parallel('ext:dev', 'script:dev', 'style:dev')),
);

/**
  Start the local server. Available options:
  @task {run}
  @arg {-o HOST} the host to start the local server (devserver.py)
  @arg {-p PORT} the port to start the local server (devserver.py)
  @arg {-a="..."} all following args are passed to dev_appserver.py
  */
gulp.task(
  'run',
  gulp.parallel('browserSync', () => {
    let k_iterator;
    let options_str;
    const argv = process.argv.slice(2);
    const known_options = {
      default: {
        // eslint-disable-next-line
        a: '',
        // eslint-disable-next-line
        o: '',
        // eslint-disable-next-line
        p: '',
      },
    };
    const options = yargs(argv);
    options_str = '-s';
    for (k_iterator in known_options.default) {
      if (options[k_iterator]) {
        if (k_iterator === 'a') {
          options_str += ` --appserver-args "${options[k_iterator]}"`;
        } else {
          options_str += ` -${k_iterator} ${options[k_iterator]}`;
        }
      }
    }
    if (options.p) {
      config.port = options.p;
    }
    if (options.o) {
      config.host = options.o;
    }
    //gulp.start('browser-sync');
    return gulp.src('run.py').pipe(
      $.start([
        {
          cmd: `python3 run.py ${options_str}`,
          match: /run.py$/,
        },
      ]),
    );
  }),
);

/*** Clean ***/

/**
  Clean project from temporary files, generated CSS & JS and
  compiled Python files.
  @task {clean}
  */
gulp.task('clean', () => {
  del('./**/*.pyc');
  del('./**/*.pyo');
  return del('./**/*.~');
});

gulp.task('clean:dev', () => {
  return del([paths.static.ext, paths.static.dev]);
});

gulp.task('clean:min', () => {
  return del([paths.static.ext, paths.static.min]);
});

gulp.task('clean:venv', () => {
  del(paths.py.lib);
  del(paths.py.lib_file);
  del(paths.dep.py);
  return del(paths.dep.py_guard);
});

/**
  Complete reset of project. Run "yarn install" after this procedure.
  @task {reset}
  */
gulp.task(
  'reset',
  gulp.series(
    gulp.parallel('clean', 'clean:dev', 'clean:min', 'clean:venv'),
    (del_paths = () => {
      del(paths.dep.bower_components);
      return del(paths.dep.node_modules);
    }),
  ),
);

/**
  Clear local datastore, blobstore, etc.
  @task {flush}
  */
gulp.task('flush', () => {
  return del(paths.temp.storage);
});

/*** Dep ***/

gulp.task('yarn', () => {
  return gulp
    .src(['./package.json', './yarn.lock'])
    .pipe($.plumber())
    .pipe(yarn());
});

/*** Watch ***/

function reload(done) {
  server.reload();
  done();
}

gulp.task('ext_watch_rebuild', (callback) => {
  return gulp.parallel(
    'copy_bower_files',
    gulp.series('clean:dev', gulp.parallel('ext:dev', 'style:dev')),
  )(callback);
});

gulp.task('watch', () => {
  $.watch(`${paths.main}/requirements*.txt`, () => {
    return gulp.series('pip')();
  });
  $.watch('package.json', () => {
    return gulp.series('yarn')();
  });
  $.watch('package.json', () => {
    return gulp.series('ext_watch_rebuild')();
  });
  $.watch('gulp/config.js', () => {
    return gulp.series('ext:dev', gulp.parallel('style:dev', 'script:dev'))();
  });
  $.watch(paths.static.ext, () => {
    return gulp.series('ext:dev')();
  });
  $.watch(`${paths.src.script}/**/*.{coffee,js}`, () => {
    return gulp.series('script:dev')();
  });
  $.watch(
    [`${paths.static.dev}/**/*.js`, `${paths.main}/**/*.{html,py}`],
    () => {
      return gulp.series(reload)();
    },
  );
  return $.watch(`${paths.src.style}/**/*.less`, () => {
    return gulp.series('style:dev')();
  });
});

/*** Build ***/

/**
  Build project to prepare it for a deployment. Minify CSS & JS files
  and pack Python dependencies into #{paths.py.lib_file}.
  @task {build}
  */
gulp.task(
  'build',
  gulp.series('clean:min', 'init', 'ext', gulp.parallel('script', 'style')),
);

/**
  Re-build project from scratch. Equivalent to "reset" and "build" tasks.
  @task {rebuild}
  */
gulp.task('rebuild', gulp.series('reset', 'build'));

/**
  Deploy project to Google App Engine.
  @task {deploy}
  @arg {dryrun} Run all preparations but do not actually deploy
  @arg {[other]} Other arguments are passed through to gcloud app deploy
  */
gulp.task(
  'deploy',
  gulp.series(
    'build',
    (gcloud = () => {
      let dryrun;
      let k_iterator;
      let options_str;
      const options = yargs(process.argv, {
        configuration: {
          'boolean-negation': false,
          'camel-case-expansion': false,
        },
      });
      delete options._;
      options_str = '';
      dryrun = '';
      for (k_iterator in options) {
        if (k_iterator === 'dryrun') {
          dryrun = 'echo DRYRUN - would run: ';
        } else {
          if (options[k_iterator] === true) {
            options[k_iterator] = '';
          }
          options_str += ` ${k_iterator.length > 1 ? '-' : ''}-${k_iterator} ${
            options[k_iterator]
          }`;
        }
      }
      return gulp.src('run.py').pipe(
        $.start([
          {
            cmd: `${dryrun}gcloud app deploy main/*.yaml${options_str}`,
            match: /run.py$/,
          },
        ]),
      );
    }),
  ),
);

/**
  Start the local server, watch for changes and reload browser automatically.
  For available options refer to "run" task.
  @task {default}
  @order {1}
  */
gulp.task('default', gulp.series('prerun', gulp.parallel('run', 'watch')));
