# https://becominghuman.ai/how-to-automatically-deskew-straighten-a-text-image-using-opencv-a0c30aed83df
import cv2
import os
import numpy as np
from PIL import Image
from img import funciones_aux
from statistics import median
import logging



# Calculate skew angle of an image
def getSkewAngle_old(cvImage, verbose=False) -> float:
    if len(cvImage.shape) == 3:
        cvImage = cv2.cvtColor(cvImage, cv2.COLOR_BGR2GRAY)

    # Prep image, copy, convert to gray scale, blur, and threshold
    newImage = cvImage.copy()
    width, height = newImage.shape
    # gray = cv2.cvtColor(newImage, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(newImage, (5, 5), 0)
    thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]

    # Apply dilate to merge text into meaningful lines/paragraphs.
    # Use larger kernel on X axis to merge characters into single line, cancelling out any spaces.
    # But use smaller kernel on Y axis to separate between different blocks of text
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (int(width * 0.8), 5))
    dilate = cv2.dilate(thresh, kernel, iterations=3)

    # Find all contours
    contours, hierarchy = cv2.findContours(dilate, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    if verbose:
        cv2.drawContours(newImage, contours, -1, (0, 255, 0), 3)
        Image.fromarray(newImage).show()

    contours = sorted(contours, key=cv2.contourArea, reverse=True)

    # Find largest contour and surround in min area box
    largestContour = contours[0]

    minAreaRect = cv2.minAreaRect(largestContour)
    if verbose:
        box = cv2.boxPoints(minAreaRect)
        box = np.int0(box)
        im = cv2.drawContours(newImage, [box], 0, (0, 0, 255), 2)
        Image.fromarray(im).show()

    # Determine the angle. Convert it to the value that was originally used to obtain skewed image
    # allContourAngles = [cv2.minAreaRect(c)[-1] for c in contours]
    # angle = sum(allContourAngles) / len(allContourAngles)
    angle = minAreaRect[-1]
    if angle < -45:
        angle = 90 + angle
    return -1.0 * angle


def getSkewAngle(cvImage, verbose, modo_calculo_angulo="con_contorno_grande") -> float:  # https://becominghuman.ai/how-to-automatically-deskew-straighten-a-text-image-using-opencv-a0c30aed83df
    # Prep image, copy, convert to gray scale, blur, and threshold
    newImage = cvImage.copy()
    if len(newImage.shape) == 3:
        gray = cv2.cvtColor(newImage, cv2.COLOR_BGR2GRAY)
    else:
        gray = newImage
    blur = cv2.GaussianBlur(gray, (9, 9), 0)
    thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]

    # Apply dilate to merge text into meaningful lines/paragraphs.
    # Use larger kernel on X axis to merge characters into single line, cancelling out any spaces.
    # But use smaller kernel on Y axis to separate between different blocks of text
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 1))
    dilate = cv2.dilate(thresh, kernel, iterations=2)
    if verbose:
        Image.fromarray(dilate).show()

    # Find all contours
    contours, hierarchy = cv2.findContours(dilate, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    if verbose:
        temp = newImage.copy()
        cv2.drawContours(temp, contours, -1, (0, 255, 0), 3)
        Image.fromarray(temp).show()

    if len(contours) == 0:
        return 0
    contours = sorted(contours, key=cv2.contourArea, reverse=True)

    if modo_calculo_angulo == "con_contorno_grande":
        # Find largest contour and surround in min area box
        largestContour = contours[0]
        minAreaRect = cv2.minAreaRect(largestContour)
        if verbose:
            box = cv2.boxPoints(minAreaRect)
            box = np.int0(box)
            im = cv2.drawContours(newImage, [box], 0, (0, 0, 255), 2)
            Image.fromarray(im).show()

        # Determine the angle. Convert it to the value that was originally used to obtain skewed image
        angle = minAreaRect[-1]
    elif modo_calculo_angulo == "con_mediana_contornos":
        angulos = [cv2.minAreaRect(cnt)[-1] for cnt in contours]
        angulos = [angulo for angulo in angulos if angulo % 1 != 0 and (-5 < angulo < 5)]  # eliminamos angulos ilogicos
        if len(angulos) == 0:
            return 0
        angle = median(angulos)
    if angle < -45:
        angle = 90 + angle
    return -1.0 * angle


# Rotate the image around its center
def rotateImage(cvImage, angle: float):
    newImage = cvImage.copy()
    (h, w) = newImage.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    newImage = cv2.warpAffine(newImage, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return newImage


# Deskew image
def deskew(cvImage, verbose, modo_calculo_angulo="con_contorno_grande", numPag=0):
    logger = logging.getLogger(__name__)
    angle = getSkewAngle(cvImage, verbose=verbose, modo_calculo_angulo=modo_calculo_angulo)
    if 84 < abs(angle) < 96:
        angle = angle + 90
        deskewed_image = rotateImage(cvImage, -1.0 * angle)
        logger.info("Se ha enderezado {} grados la página {}".format(round(angle, 1), numPag))

        # Stack the two images side by side, then show the image after:
        debug_img = np.hstack([cvImage, deskewed_image])
        debug_img_rgb = pintar_horizontales(debug_img, cada=400)
    else:
        debug_img = np.hstack([cvImage, cvImage])
        debug_img_rgb = pintar_horizontales(debug_img, cada=400)
        deskewed_image = cvImage
    if verbose:
        # Now show the image
        cv2.namedWindow('image', cv2.WINDOW_KEEPRATIO)
        cv2.imshow("image", debug_img_rgb)
        cv2.waitKey(3)
    return deskewed_image, debug_img_rgb


def deskew_russss(im, max_skew=10):  # https://gist.github.com/russss/922be97d2a65eb534744c5a4054ff88d
    height, width = im.shape

    # Create a grayscale image and denoise it
    if len(im.shape) == 3:
        im_gs = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    else:
        im_gs = im
    im_gs = cv2.fastNlMeansDenoising(im_gs, h=3)

    # Create an inverted B&W copy using Otsu (automatic) thresholding
    im_bw = cv2.threshold(im_gs, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]

    # Detect lines in this image. Parameters here mostly arrived at by trial and error.
    lines = cv2.HoughLinesP(
        im_bw, 1, np.pi / 180, 200, minLineLength=width / 12, maxLineGap=width / 150
    )

    # Collect the angles of these lines (in radians)
    angles = []
    for line in lines:
        x1, y1, x2, y2 = line[0]
        angles.append(np.arctan2(y2 - y1, x2 - x1))

    # If the majority of our lines are vertical, this is probably a landscape image
    landscape = np.sum([abs(angle) > np.pi / 4 for angle in angles]) > len(angles) / 2

    # Filter the angles to remove outliers based on max_skew
    if landscape:
        angles = [
            angle
            for angle in angles
            if np.deg2rad(90 - max_skew) < abs(angle) < np.deg2rad(90 + max_skew)
        ]
    else:
        angles = [angle for angle in angles if abs(angle) < np.deg2rad(max_skew)]

    if len(angles) < 5:
        # Insufficient data to deskew
        return im

    # Average the angles to a degree offset
    angle_deg = np.rad2deg(np.median(angles))

    # If this is landscape image, rotate the entire canvas appropriately
    if landscape:
        if angle_deg < 0:
            im = cv2.rotate(im, cv2.ROTATE_90_CLOCKWISE)
            angle_deg += 90
        elif angle_deg > 0:
            im = cv2.rotate(im, cv2.ROTATE_90_COUNTERCLOCKWISE)
            angle_deg -= 90

    # Rotate the image by the residual offset
    M = cv2.getRotationMatrix2D((width / 2, height / 2), angle_deg, 1)
    im = cv2.warpAffine(im, M, (width, height), borderMode=cv2.BORDER_REPLICATE)
    return im
    # tampoco funciona


def pintar_horizontales(image, cada=400):
    """pintar horizontales cada x pixeles para comprobar si la imagen está rotada"""

    height, width = image.shape
    rgb = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
    y = cada
    while y < height:
        cv2.line(rgb, (0, y), (width, y), (255, 0, 0), thickness=4)
        y += cada
    return rgb

# deskewed = deskew(image)
# Image.fromarray(deskewed).show()
# cv2.imwrite(os.path.join("./test", "deskewed.png"), image)
