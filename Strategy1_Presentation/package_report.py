"""Package the rendered review PDF and its external numerical attachments."""
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


def main():
    folder = Path(__file__).resolve().parent
    attachments = folder / 'attachments'
    data_paths = []
    for line in (attachments / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        expected, name = line.split('  ', 1)
        actual = hashlib.sha256((attachments / name).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f'Attachment checksum mismatch: {name}')
        data_paths.append(attachments / name)
    basename = 'CPS_Proposed_Strategy1_G17_Compressor_Inlet_Protection_rev01'
    pdf = folder / f'{basename}.pdf'
    if not pdf.read_bytes().startswith(b'%PDF-'):
        raise ValueError('Render the PDF before packaging')
    paths = [pdf, attachments/'README.md', attachments/'SHA256SUMS.txt']
    paths += data_paths
    destination = folder / f'{basename}_Review_Package.zip'
    with ZipFile(destination, 'w', compression=ZIP_DEFLATED) as package:
        for path in paths:
            package.write(path, arcname=path.relative_to(folder).as_posix())
    with ZipFile(destination) as package:
        if package.testzip() is not None:
            raise ValueError('Review package failed archive verification')
    print(f'Created {destination.name}: PDF and {len(paths)-1} attachment files')


if __name__ == '__main__':
    main()
