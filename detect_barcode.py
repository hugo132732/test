import numpy as np
import imutils
import cv2
import deskew


def detect_barcode(image, verbose=False):
    if len(image) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image
    img_bin = cv2.adaptiveThreshold(
        ~gray,
        255,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY,
        15,
        -2,
    )

    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 20))
    vertically_opened = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, vertical_kernel)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", vertically_opened)
        cv2.waitKey(0)
    # compute the Scharr gradient magnitude representation of the images
    # in both the x and y direction using OpenCV 2.4
    # Esto es una especie de edge detection de verticales y horizontales
    ddepth = cv2.cv.CV_32F if imutils.is_cv2() else cv2.CV_32F
    gradX = cv2.Sobel(vertically_opened, ddepth=ddepth, dx=1, dy=0, ksize=-1)
    gradY = cv2.Sobel(vertically_opened, ddepth=ddepth, dx=0, dy=1, ksize=-1)
    # subtract the y-gradient from the x-gradient
    gradient = cv2.subtract(gradX, gradY)
    gradient = cv2.convertScaleAbs(gradient)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", gradient)
        cv2.waitKey(0)

    # blur and threshold the image
    blurred = cv2.blur(gradient, (9, 9))
    (_, thresh) = cv2.threshold(blurred, 60, 255, cv2.THRESH_BINARY)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", thresh)
        cv2.waitKey(0)

    # construct a closing kernel and apply it to the thresholded image. This kernel has a width that is larger than the height, thus allowing us to close the gaps between vertical stripes of the barcode.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (21, 7))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", closed)
        cv2.waitKey(0)

    # perform a series of erosions and dilations, para eliminar otras detecciones de la imagen que no sean rectangulos. Lo veo poco robusto
    closed2 = cv2.morphologyEx(closed, cv2.MORPH_OPEN, np.ones((20, 5), np.uint8))
    # closed = cv2.erode(closed, np.ones((20,5),np.uint8), iterations=4)
    # closed = cv2.dilate(closed, np.ones((20,5),np.uint8), iterations=4)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", closed2)
        cv2.waitKey(0)

    # find the contours in the thresholded image, then sort the contours
    # by their area, keeping only the largest one
    cnts = cv2.findContours(closed2.copy(), cv2.RETR_EXTERNAL,
                            cv2.CHAIN_APPROX_SIMPLE)
    cnts2 = imutils.grab_contours(cnts)

    # Filter out rectangles that are too narrow or too short.
    MIN_RECT_WIDTH = 500
    MIN_RECT_HEIGHT = 80

    cnts3 = []
    for c in cnts2:
        x, y, w, h = cv2.boundingRect(c)
        if w > MIN_RECT_WIDTH and h > MIN_RECT_HEIGHT:
            cnts3.append(c)
    if len(cnts3) == 0:
        return None, image
    if verbose:
        im = image.copy()
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2RGB)
        cv2.drawContours(im, cnts3, -1, (0, 255, 0), 3)
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", im)
        cv2.waitKey(0)

    c = sorted(cnts3, key=cv2.contourArea, reverse=True)[0]
    # compute the rotated bounding box of the largest contour
    rect = cv2.minAreaRect(c)
    box = cv2.cv.BoxPoints(rect) if imutils.is_cv2() else cv2.boxPoints(rect)
    box = np.int0(box)
    # draw a bounding box arounded the detected barcode and display the
    # image
    if verbose:
        im = image.copy()
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2RGB)
        cv2.drawContours(im, [box], -1, (0, 255, 0), 3)
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", im)
        cv2.waitKey(0)

    cropped_barcode = image[max(0, min([item[1] for item in box])):max([item[1] for item in box]),
                      min([item[0] for item in box]):max([item[0] for item in box])]
    # debajo_barcode = image[max([item[1] for item in box]): max([item[1] for item in box])+200,
    #                    min([item[0] for item in box])-100:max([item[0] for item in box])+100]

    todo = image[max(0,min([item[1] for item in box])):max([item[1] for item in box]) + 200,
           min([item[0] for item in box]) - 100:max([item[0] for item in box]) + 100].copy()

    # pintar de blanco donde estaba el barcode para evitar problemas que pueda crear por estar a la misma altura que otra linea
    image[min([item[1] for item in box]):max([item[1] for item in box]) + 200,
    min([item[0] for item in box]) - 100:max([item[0] for item in box]) + 100] = 255
    # # y reemplazamos en disco esa imagen
    # cv2.imwrite(path, image)

    deskewed_cropped_barcode, _ = deskew.deskew(todo, verbose=verbose)

    # una vez enderezado nos quedamos solo con lo de debajo del codigo de barras
    h, w = cropped_barcode.shape
    result = deskewed_cropped_barcode[h - 10:, :]

    copia = result.copy()
    img_bin = cv2.adaptiveThreshold(
        ~result,
        255,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY,
        15,
        -2,
    )
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (21, 21))
    kernel_opened = cv2.morphologyEx(img_bin, cv2.MORPH_CLOSE, kernel)
    # Image.fromarray(kernel_opened).show()
    cnts = cv2.findContours(kernel_opened, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cnts = imutils.grab_contours(cnts)
    cv2.drawContours(copia, cnts, -1, (0, 255, 0), 3)
    # Image.fromarray(copia).show()
    # Filter out rectangles that are too narrow or too short.
    MIN_RECT_WIDTH = 500

    copia2 = result.copy()
    cnts2 = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if w > MIN_RECT_WIDTH:
            cnts2.append(c)
    cv2.drawContours(copia2, cnts2, -1, (0, 255, 0), 3)
    # Image.fromarray(copia2).show()

    if len(cnts2) == 0:
        return None, image
    c = sorted(cnts2, key=cv2.contourArea, reverse=True)[0]
    rect = cv2.minAreaRect(c)
    box = cv2.cv.BoxPoints(rect) if imutils.is_cv2() else cv2.boxPoints(rect)
    box = np.int0(box)

    if verbose:
        im = result.copy()
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2RGB)
        cv2.drawContours(im, [box], -1, (0, 255, 0), 3)
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", im)
        cv2.waitKey(0)

    cropped = result[min([item[1] for item in box]):max([item[1] for item in box]) + 5,
              min([item[0] for item in box]) - 3:max([item[0] for item in box]) + 3]

    enlarge_cropped = cv2.copyMakeBorder(cropped, 5, 5, 5, 5, cv2.BORDER_REPLICATE)

    return enlarge_cropped, image


def detect_vertical_barcode(image, verbose=False):
    if len(image) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image
    img_bin = cv2.adaptiveThreshold(
        ~gray,
        255,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY,
        15,
        -2,
    )

    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (20, 1))
    vertically_opened = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, vertical_kernel)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", vertically_opened)
        cv2.waitKey(0)
    # compute the Scharr gradient magnitude representation of the images
    # in both the x and y direction using OpenCV 2.4
    # Esto es una especie de edge detection de verticales y horizontales
    ddepth = cv2.cv.CV_32F if imutils.is_cv2() else cv2.CV_32F
    gradX = cv2.Sobel(vertically_opened, ddepth=ddepth, dx=1, dy=0, ksize=-1)
    gradY = cv2.Sobel(vertically_opened, ddepth=ddepth, dx=0, dy=1, ksize=-1)
    # subtract the y-gradient from the x-gradient
    gradient = cv2.subtract(gradX, gradY)
    gradient = cv2.convertScaleAbs(gradient)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", gradient)
        cv2.waitKey(0)

    # blur and threshold the image
    blurred = cv2.blur(gradient, (9, 9))
    (_, thresh) = cv2.threshold(blurred, 60, 255, cv2.THRESH_BINARY)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", thresh)
        cv2.waitKey(0)

    # construct a closing kernel and apply it to the thresholded image. This kernel has a width that is larger than the height, thus allowing us to close the gaps between vertical stripes of the barcode.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (21, 7))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", closed)
        cv2.waitKey(0)

    # perform a series of erosions and dilations, para eliminar otras detecciones de la imagen que no sean rectangulos. Lo veo poco robusto
    closed2 = cv2.morphologyEx(closed, cv2.MORPH_OPEN, np.ones((20, 5), np.uint8))
    # closed = cv2.erode(closed, np.ones((20,5),np.uint8), iterations=4)
    # closed = cv2.dilate(closed, np.ones((20,5),np.uint8), iterations=4)
    if verbose:
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", closed2)
        cv2.waitKey(0)

    # find the contours in the thresholded image, then sort the contours
    # by their area, keeping only the largest one
    cnts = cv2.findContours(closed2.copy(), cv2.RETR_EXTERNAL,
                            cv2.CHAIN_APPROX_SIMPLE)
    cnts2 = imutils.grab_contours(cnts)

    # Filter out rectangles that are too narrow or too short.
    MIN_RECT_WIDTH = 80
    MIN_RECT_HEIGHT = 500

    cnts3 = []
    for c in cnts2:
        x, y, w, h = cv2.boundingRect(c)
        if w > MIN_RECT_WIDTH and h > MIN_RECT_HEIGHT:
            cnts3.append(c)
    if len(cnts3) == 0:
        return None, image
    if verbose:
        im = image.copy()
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2RGB)
        cv2.drawContours(im, cnts3, -1, (0, 255, 0), 3)
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", im)
        cv2.waitKey(0)

    c = sorted(cnts3, key=cv2.contourArea, reverse=True)[0]
    # compute the rotated bounding box of the largest contour
    rect = cv2.minAreaRect(c)
    box = cv2.cv.BoxPoints(rect) if imutils.is_cv2() else cv2.boxPoints(rect)
    box = np.int0(box)
    # draw a bounding box arounded the detected barcode and display the
    # image
    if verbose:
        im = image.copy()
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2RGB)
        cv2.drawContours(im, [box], -1, (0, 255, 0), 3)
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", im)
        cv2.waitKey(0)

    cropped_barcode = image[max(0, min([item[1] for item in box])):max([item[1] for item in box]),
                      min([item[0] for item in box]):max([item[0] for item in box])]
    # debajo_barcode = image[max([item[1] for item in box]): max([item[1] for item in box])+200,
    #                    min([item[0] for item in box])-100:max([item[0] for item in box])+100]

    todo = image[max(0, min([item[1] for item in box])):max([item[1] for item in box]),
           min([item[0] for item in box]):max([item[0] for item in box]) + 200].copy()

    # pintar de blanco donde estaba el barcode para evitar problemas que pueda crear por estar a la misma altura que otra linea
    image[min([item[1] for item in box])-100:max([item[1] for item in box]) + 100,
    min([item[0] for item in box]):max([item[0] for item in box]) + 200] = 255
    # # y reemplazamos en disco esa imagen
    # cv2.imwrite(path, image)

    deskewed_cropped_barcode = todo# deskewed_cropped_barcode, _ = deskew.deskew(todo, verbose=verbose)

    # una vez enderezado nos quedamos solo con lo de debajo del codigo de barras
    h, w = cropped_barcode.shape
    result = deskewed_cropped_barcode[: , (w- 10) :]

    copia = result.copy()
    img_bin = cv2.adaptiveThreshold(
        ~result,
        255,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY,
        15,
        -2,
    )
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (21, 21))
    kernel_opened = cv2.morphologyEx(img_bin, cv2.MORPH_CLOSE, kernel)
    # Image.fromarray(kernel_opened).show()
    cnts = cv2.findContours(kernel_opened, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cnts = imutils.grab_contours(cnts)
    cv2.drawContours(copia, cnts, -1, (0, 255, 0), 3)
    # Image.fromarray(copia).show()
    # Filter out rectangles that are too narrow or too short.
    MIN_RECT_WIDTH = 500

    copia2 = result.copy()
    cnts2 = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if w > MIN_RECT_WIDTH:
            cnts2.append(c)
    cv2.drawContours(copia2, cnts2, -1, (0, 255, 0), 3)
    # Image.fromarray(copia2).show()

    if len(cnts2) == 0:
        return None, image
    c = sorted(cnts2, key=cv2.contourArea, reverse=True)[0]
    rect = cv2.minAreaRect(c)
    box = cv2.cv.BoxPoints(rect) if imutils.is_cv2() else cv2.boxPoints(rect)
    box = np.int0(box)

    if verbose:
        im = result.copy()
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2RGB)
        cv2.drawContours(im, [box], -1, (0, 255, 0), 3)
        cv2.namedWindow('image', cv2.WINDOW_NORMAL)
        cv2.imshow("image", im)
        cv2.waitKey(0)

    cropped = result[min([item[1] for item in box]):max([item[1] for item in box]) + 5,
              min([item[0] for item in box]) - 3:max([item[0] for item in box]) + 3]

    enlarge_cropped = cv2.copyMakeBorder(cropped, 5, 5, 5, 5, cv2.BORDER_REPLICATE)

    return enlarge_cropped, image
